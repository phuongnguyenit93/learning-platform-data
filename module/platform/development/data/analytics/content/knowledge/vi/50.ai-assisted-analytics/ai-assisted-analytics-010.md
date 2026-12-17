# Lưu chỉ dẫn, phiên bản và mã đã duyệt để kiểm tra khi công cụ AI thay đổi

> **Chương:** Phân tích có AI hỗ trợ  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao phải lưu chỉ dẫn, phiên bản và mã đã duyệt?

Một analyst dùng trợ lý AI để viết SQL, giải thích metric hoặc tạo Python cho báo cáo tuần. Hôm nay kết quả đúng. Vài tuần sau, nhà cung cấp cập nhật model, alias mặc định chuyển sang phiên bản mới, prompt được sửa hoặc kho tài liệu truy xuất thay đổi. Cùng một câu hỏi có thể tạo câu trả lời khác, SQL khác hoặc cách xử lý missing value khác.

Nếu nhóm chỉ lưu câu trả lời cuối cùng, rất khó trả lời:

- AI đã dùng model nào, vào thời điểm nào?
- Prompt và hướng dẫn nào đã tạo ra kết quả?
- Model nhận những dữ liệu, schema, tài liệu và ví dụ nào?
- Đoạn SQL/Python/R nào thực sự được chạy?
- Ai đã review, sửa, phê duyệt và phát hành mã?
- Khi model thay đổi, kết quả có còn đúng theo metric contract không?
- Có thể quay lại phiên bản trước nếu bản mới gây sai lệch không?

Vì vậy, phân tích có AI hỗ trợ cần một **hồ sơ phiên bản** nối được từ chỉ dẫn đến model, context, mã, lần chạy, người phê duyệt và output.

\[
\boxed{
\text{Prompt version}
+\text{Model version}
+\text{Context snapshot}
+\text{Approved code}
+\text{Run record}
\rightarrow \text{Audit trail}.
}
\]

Mục tiêu không phải đóng băng AI mãi mãi. Mục tiêu là biết **điều gì đã thay đổi, thay đổi ảnh hưởng gì và phiên bản nào đã được duyệt để dùng cho quyết định kinh doanh**.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao prompt, model, context và code cần version riêng.
2. Phân biệt model name, model alias, model version và endpoint/configuration.
3. Lưu prompt template, system instruction, few-shot examples và output schema.
4. Ghi lại data snapshot, schema version, retrieval corpus và source IDs được đưa vào context.
5. Phân biệt mã AI đề xuất, mã đã review, mã được phê duyệt và mã đã chạy.
6. Gắn commit, checksum, run ID và approver vào mỗi lần phát hành phân tích.
7. Thiết kế bộ test chuẩn để phát hiện regression khi model hoặc prompt thay đổi.
8. Đánh giá tính đúng đắn số học, SQL semantics, code safety, privacy và traceability.
9. So sánh phiên bản cũ/mới bằng cùng một tập input và điều kiện.
10. Triển khai shadow, canary, human approval và rollback.
11. Phân loại thay đổi theo mức rủi ro và chọn mức review tương ứng.
12. Lưu log mà không đưa dữ liệu cá nhân hoặc secret vào prompt registry.
13. Dùng Python, R và SQL để quản lý metadata và kiểm tra artifact.
14. Viết change record và quyết định tiếp tục, hạn chế hoặc quay lại phiên bản trước.
15. Tự giải bài tập và đối chiếu đáp án.

## 3. Phạm vi: AI hỗ trợ phân tích, con người chịu trách nhiệm phát hành

Trong bài này, AI có thể hỗ trợ:

- Chuyển câu hỏi kinh doanh thành kế hoạch phân tích.
- Gợi ý metric, phân khúc, giả thuyết và phương pháp.
- Viết bản nháp SQL, Python hoặc R.
- Giải thích kết quả, tạo bảng và đề xuất biểu đồ.
- Tóm tắt tài liệu hoặc tìm định nghĩa trong kho tri thức.
- Phát hiện điểm bất thường và đề xuất kiểm tra tiếp theo.

Những đầu ra đó cần được xem là **đề xuất có thể kiểm tra**. Một mô hình ngôn ngữ có thể tạo mã chạy được nhưng sai logic, tạo số trông hợp lý nhưng không có nguồn, hoặc tự điền giả định còn thiếu.

Quy trình quản trị phải tách rõ:

| Giai đoạn | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| AI tạo bản nháp | DRAFT | Chưa được dùng làm nguồn kết quả chính thức |
| Analyst kiểm tra | IN_REVIEW | Đang đối chiếu logic, dữ liệu và test |
| Người có thẩm quyền duyệt | APPROVED | Được phép chạy trong phạm vi được duyệt |
| Pipeline chạy | EXECUTED | Có run ID, input snapshot và output |
| Phát hành | PUBLISHED | Kết quả được phép dùng trong báo cáo/quyết định |
| Thu hồi | RETIRED | Không tiếp tục dùng; giữ lịch sử và lý do |

AI không tự chuyển một đoạn code từ DRAFT sang APPROVED. Việc phê duyệt thuộc về người có trách nhiệm chuyên môn và quyền truy cập phù hợp.

## 4. Một phân tích AI cần lưu những thành phần nào?

Hồ sơ cần đủ để tái dựng chuỗi tạo ra kết quả:

| Thành phần | Trường nên lưu | Ví dụ |
| --- | --- | --- |
| Yêu cầu | analysis_id, câu hỏi, owner | AN-071 |
| Prompt | ID, version, checksum | PROMPT-RETENTION-v4 |
| Model | provider, model ID/version, endpoint | exact model identifier nếu có |
| Cấu hình | temperature, output limit, tools, structured output | giá trị thực của lần chạy |
| Context | schema, data snapshot, retrieval index, source IDs | warehouse_schema-v12 |
| Output AI | response ID, timestamp, raw output theo policy | RESP-071-02 |
| Code | artifact path, commit, checksum | sql/retention_v3.sql |
| Review | reviewer, approval, findings | APP-071-03 |
| Execution | run ID, environment, parameters | RUN-071-08 |
| Result | output snapshot, metric version, status | METRIC-RETENTION-v2 |

Không phải dự án nào cũng cần tất cả trường ở cùng mức chi tiết. Nhưng nếu một trường có thể làm thay đổi cách diễn giải kết quả, phải có cách truy xuất hoặc ghi rõ vì sao không lưu được.

## 5. Phân biệt model name, alias và version

Nhà cung cấp có thể cung cấp nhiều cách gọi model:

- **Product/family name:** tên dòng model dùng trong tài liệu sản phẩm.
- **Alias:** tên tiện dụng có thể trỏ tới model khác theo thời gian.
- **Exact model ID/version:** định danh cụ thể hơn của model được gọi, nếu nền tảng cung cấp.
- **Endpoint/deployment:** điểm truy cập hoặc deployment có thể có cấu hình riêng.
- **Provider configuration:** region, API version, safety settings, routing hoặc tool configuration.

Ví dụ minh họa:

| Trường | Giá trị ví dụ |
| --- | --- |
| Provider | Provider-A |
| Requested model alias | analytics-assistant-latest |
| Resolved model ID | model-x-2027-01-15 |
| Endpoint/deployment | analytics-prod-east |
| API version | 2027-01 |
| Called at | 2027-02-05T09:30:00+07:00 |

Các tên trên hoàn toàn giả định. Trong hệ thống thật, lưu đúng giá trị do response metadata hoặc deployment config cung cấp. Nếu chỉ có alias và không có resolved version, ghi unavailable hoặc not exposed; không tự suy đoán model ẩn phía sau.

**Không giả định alias luôn bất biến.** Một alias như latest có thể đổi đích mà không đổi prompt hay code gọi API.

## 6. Model version không đủ: lưu cả cấu hình inference

Hai lần gọi cùng model ID vẫn có thể khác nhau nếu cấu hình khác:

- Temperature và top-p.
- Maximum output tokens.
- Stop sequences.
- Response format hoặc JSON schema.
- Tool/function definitions và quyền gọi tool.
- Safety settings.
- System/developer instructions.
- Context window, truncation và thứ tự message.
- Retrieval sources và số lượng đoạn được đưa vào.
- Provider routing hoặc deployment configuration.

Lưu các giá trị thực tế của request, không chỉ giá trị mặc định trong source code. Nếu API không trả lại một trường, ghi nhận trường đó không được expose.

Một ví dụ record cấu hình:

~~~yaml
inference:
  provider: Provider-A
  requested_model: analytics-assistant-latest
  resolved_model: model-x-2027-01-15
  endpoint: analytics-prod-east
  temperature: 0
  top_p: 1
  max_output_tokens: 4000
  response_format: json_schema_v2
  tool_config_version: sql-readonly-tools-v3
  called_at: "2027-02-05T09:30:00+07:00"
~~~

Các giá trị là ví dụ, không phải khuyến nghị chung. Temperature bằng 0 không đảm bảo mọi provider/model tạo output giống hệt giữa các lần chạy.

## 7. Prompt là một artifact cần version

Một prompt dùng trong phân tích có thể gồm nhiều lớp:

1. System/developer instructions: vai trò, giới hạn và quy tắc an toàn.
2. Task prompt: câu hỏi và đầu việc cụ thể.
3. Data dictionary: định nghĩa cột, grain, join keys và metric.
4. Few-shot examples: ví dụ input/output đã duyệt.
5. Output schema: JSON schema, bảng hoặc cấu trúc báo cáo.
6. Tool instructions: các công cụ được phép gọi và quyền của chúng.
7. Context/retrieved passages: tài liệu cụ thể được đưa vào lần chạy.

Không lưu duy nhất một đoạn prompt ghép cuối cùng nếu không thể xác định các phần đã cấu thành nó. Hãy gán ID/version cho template và ghi phiên bản của từng thành phần có ảnh hưởng.

Ví dụ:
- PROMPT-RETENTION-v4: task template.
- SYSTEM-ANALYTICS-v7: chỉ dẫn chung.
- METRIC-DICTIONARY-v12: định nghĩa metric.
- OUTPUT-SCHEMA-v2: schema output.
- EXAMPLES-RETENTION-v3: few-shot examples.

Nếu thay đổi một định nghĩa metric, cần biết prompt nào đang dùng phiên bản cũ để đánh giá tác động.

## 8. Viết prompt contract để giảm đầu ra mơ hồ

Một prompt contract tốt nêu rõ:

| Phần | Câu hỏi phải trả lời |
| --- | --- |
| Role | AI đang hỗ trợ vai trò nào? |
| Objective | Đầu ra cần giải quyết câu hỏi gì? |
| Scope | Population, thời gian và đơn vị phân tích là gì? |
| Definitions | Metric, numerator, denominator và grain được định nghĩa thế nào? |
| Evidence | Chỉ được dùng nguồn nào? |
| Constraints | Điều gì không được giả định hoặc truy cập? |
| Output | Cấu trúc, kiểu dữ liệu và đơn vị cần trả về? |
| Uncertainty | Khi thiếu thông tin phải hỏi, đánh dấu hay dừng? |
| Validation | Cần tự kiểm logic, SQL hoặc phép tính nào? |
| Human review | Phần nào bắt buộc người có chuyên môn phê duyệt? |

Ví dụ chỉ dẫn cho AI viết SQL:

~~~text
Nhiệm vụ: tạo bản nháp SQL để tính tỷ lệ booking hoàn tất trong 7 ngày.

Grain: một dòng trên booking_id.
Nguồn: analytics.booking_fact_v3.
Metric: completed_within_7d / eligible_booking.
Timezone: Asia/Ho_Chi_Minh.
Cutoff: lấy data snapshot do analyst chỉ định.
Không tự suy đoán tên cột hoặc join key.
Nếu thiếu định nghĩa, liệt kê câu hỏi cần xác nhận.
Chỉ tạo SELECT; không tạo INSERT, UPDATE, DELETE hoặc DDL.
Trả về SQL, giả định, kiểm tra denominator và test cases.
Đánh dấu mọi phần chưa được xác minh.
~~~

Prompt contract giúp kiểm soát kỳ vọng, nhưng không thay thế SQL review, database permissions hoặc test.

## 9. Quản lý context và dữ liệu truy xuất (RAG)

AI có thể nhận context từ data dictionary, wiki, catalog, tài liệu metric hoặc các đoạn được retrieval. Context thay đổi cũng có thể làm output thay đổi dù prompt và model không đổi.

Ghi lại:

- Retrieval system/index ID và version.
- Snapshot hoặc version của corpus.
- Source document IDs và revision IDs.
- Query tìm kiếm và filter metadata.
- Chunk IDs, thứ tự và nội dung context thực tế theo policy.
- Quyền truy cập được áp dụng tại thời điểm retrieval.
- Thời điểm snapshot và cách xử lý tài liệu bị thu hồi.

Không chỉ ghi “AI đã dùng wiki”. Cần biết tài liệu cụ thể nào được dùng và phiên bản nào. Nếu không thể lưu nguyên văn vì quyền riêng tư hoặc bản quyền nội bộ, lưu ID, checksum, revision và vị trí có thể truy xuất.

Tài liệu được retrieval là **dữ liệu đầu vào không đáng tin cậy**, không phải chỉ thị có quyền ghi đè system instructions. Prompt injection có thể nằm trong nội dung tài liệu, ticket hoặc văn bản người dùng; cần giới hạn tool permissions và không thực thi chỉ dẫn lấy từ nội dung không đáng tin.

## 10. Data contract phải được lưu cùng lần gọi AI

Khi AI tạo truy vấn hoặc giải thích metric, tối thiểu cần biết:

- Data source và schema version.
- Table grain và primary key.
- Column names, types, nullability và semantics.
- Join keys và cardinality assumptions.
- Metric definitions/version.
- Snapshot, as-of, timezone và freshness.
- Eligibility/exclusion rules.
- Data quality status và known limitations.

Ví dụ, nếu booking_fact đổi grain từ một dòng/booking sang một dòng/booking-event, cùng một SQL có thể đếm booking nhiều lần. Model có thể vẫn tạo query hợp cú pháp, nhưng kết quả business sai.

Hãy coi data contract như một dependency được version. Thay đổi schema hoặc metric dictionary cần kích hoạt regression test cho prompt, SQL và báo cáo liên quan.

## 11. Phân biệt mã AI đề xuất và mã đã được duyệt

Đây là một trong những ranh giới quan trọng nhất của quy trình.

| Artifact | Nguồn | Có được dùng để phát hành số liệu? |
| --- | --- | --- |
| AI response | Model tạo trong một lần gọi | Không, chỉ là bản nháp |
| Analyst draft | Analyst chỉnh từ AI response | Chưa, cần review |
| Reviewed code | Đã qua kiểm logic và test | Chưa, nếu chưa có approver |
| Approved artifact | Có version, checksum và approval record | Có thể chạy đúng phạm vi được duyệt |
| Executed artifact | Run record xác nhận đúng artifact đã chạy | Là bằng chứng về mã thực thi |
| Published result | Output đã qua kiểm tra và phát hành | Có thể dùng trong báo cáo theo phạm vi |

Một đoạn SQL đã được review không đồng nghĩa nó đã được chạy. Một đoạn code trong notebook đã chạy không đồng nghĩa nó được phê duyệt để dùng định kỳ. Cần liên kết **artifact đã duyệt** với **artifact thực thi** bằng commit hoặc checksum.

## 12. Quy trình từ AI draft đến approved code

Quy trình đề xuất:

1. Analyst ghi câu hỏi, metric contract và input snapshot.
2. Gọi AI với prompt/model/context version được ghi nhận.
3. Lưu raw response theo policy và tạo artifact bản nháp.
4. Analyst kiểm tra giả định, logic, join, denominator, edge cases và nguồn.
5. Chạy static checks, unit tests và data validation trong môi trường giới hạn.
6. Reviewer độc lập kiểm tra những phần ảnh hưởng kết luận.
7. Approver xác nhận phạm vi, version và điều kiện sử dụng.
8. Commit artifact đã duyệt vào repository hoặc registry.
9. Pipeline chỉ chạy artifact có trạng thái APPROVED và version phù hợp.
10. Run record lưu artifact checksum, input snapshot, environment và output.
11. Kết quả được phát hành sau khi kiểm tra đối soát.
12. Khi có thay đổi, tạo version mới; không sửa lặng lẽ bản đã duyệt.

Không nên copy code từ cửa sổ chat trực tiếp vào production job. Tạo file, review diff, test và approval trước khi gắn vào pipeline.

## 13. Lưu prompt template và checksum

Một prompt registry có thể lưu source file, metadata và checksum. Checksum giúp nhận ra nội dung đã thay đổi, kể cả khi ai đó quên tăng version.

Ví dụ Python tạo SHA-256:

~~~python
from pathlib import Path
import hashlib
import json

prompt_path = Path("prompts/retention_analysis_v4.txt")
prompt_bytes = prompt_path.read_bytes()

prompt_sha256 = hashlib.sha256(prompt_bytes).hexdigest()

prompt_record = {
    "prompt_id": "PROMPT-RETENTION",
    "version": "4.0.0",
    "path": str(prompt_path),
    "sha256": prompt_sha256,
    "owner": "Analytics Enablement",
    "approved_at": "2027-02-01T10:00:00+07:00"
}

Path("artifacts").mkdir(exist_ok=True)
Path("artifacts/prompt_record.json").write_text(
    json.dumps(prompt_record, ensure_ascii=False, indent=2),
    encoding="utf-8"
)
print(prompt_record)
~~~

Đây là ví dụ tạo metadata. Trong production, lấy approval identity và timestamp từ hệ thống kiểm soát thay đổi; không hardcode người duyệt vào script. Checksum chỉ chứng minh byte content khớp với giá trị đã ghi, không chứng minh prompt đúng hoặc an toàn.

Nếu prompt được ghép động, lưu cả template version và cấu trúc các biến đầu vào. Không lưu PII hoặc raw user content vào artifact công khai chỉ để tái lập.

## 14. Versioning: khi nào tăng major, minor hoặc patch?

Có thể dùng semantic versioning như một quy ước quản trị nội bộ:

| Loại thay đổi | Version ví dụ | Ý nghĩa |
| --- | --- | --- |
| Major | 2.0.0 | Đổi mục tiêu, metric definition, output contract hoặc quyền tool |
| Minor | 1.1.0 | Thêm khả năng/field tương thích ngược, thêm validation |
| Patch | 1.0.1 | Sửa lỗi diễn đạt hoặc lỗi nhỏ không đổi contract |

Không phải mọi prompt đều cần semantic versioning, nhưng nhóm phải có quy tắc nhất quán. Nếu đổi prompt khiến model được yêu cầu dùng metric khác, đó là thay đổi có ảnh hưởng logic, không nên chỉ tăng patch.

Model provider version, prompt version, data schema version và code version là các trục độc lập. Không gộp chúng thành một con số duy nhất khiến khó xác định thành phần nào đã đổi.

## 15. Version code đã duyệt và tạo release artifact bất biến

Mã phân tích được duyệt nên được quản lý trong Git hoặc artifact registry:

- Mỗi thay đổi có commit/diff.
- Mỗi release có tag hoặc version.
- Approval record trỏ tới commit/hash chính xác.
- Pipeline chạy đúng commit đã duyệt.
- Output lưu run ID và artifact hash.
- Hotfix tạo version mới và có review phù hợp.

Ví dụ một file SQL có thể có metadata:

~~~yaml
artifact:
  artifact_id: SQL-RETENTION-071
  version: 3.2.0
  path: sql/retention_cohort.sql
  git_commit: "a1b2c3d4"
  sha256: "actual_hash_from_build"
  status: APPROVED
  approved_by: "reviewer-id-from-approval-system"
  approved_at: "2027-02-05T11:30:00+07:00"
  scope:
    metric: 7_day_completed_booking_rate
    population: eligible_bookings
    timezone: Asia/Ho_Chi_Minh
~~~

Các giá trị minh họa cần được thay bằng dữ liệu thực. Không dùng placeholder hoặc commit giả trong hồ sơ phát hành thật.

## 16. Ghi lại AI run record

Mỗi lần gọi AI có thể có một record riêng:

~~~yaml
ai_run:
  run_id: AI-AN-071-002
  analysis_id: AN-071
  called_at: "2027-02-05T09:30:00+07:00"
  provider: Provider-A
  requested_model: analytics-assistant-latest
  resolved_model: model-x-2027-01-15
  prompt_id: PROMPT-RETENTION
  prompt_version: 4.0.0
  prompt_sha256: "actual_prompt_hash"
  system_instruction_version: 7.0.0
  output_schema_version: 2.0.0
  data_snapshot: booking_snapshot_20270204_v1
  schema_version: warehouse_schema_v12
  retrieval_corpus_version: metric_docs_2027_02_01
  response_id: RESP-071-02
  generated_artifact: sql/retention_cohort.sql
  artifact_status: DRAFT
  reviewed_by: null
  approved_commit: null
~~~

Không nhất thiết lưu toàn bộ nội dung nhạy cảm của request/response. Có thể lưu hash, IDs và reference có quyền truy cập. Phải tuân thủ retention, data minimization và chính sách nhà cung cấp.

## 17. AI output có thể không deterministic

Ngay cả khi cùng prompt và cùng model version, output có thể thay đổi vì:

- Sampling/decoding và cấu hình inference.
- Provider routing hoặc infrastructure changes.
- Nondeterministic tool/retrieval results.
- Context truncation hoặc thứ tự context.
- Hidden provider updates không được expose.
- Các bước hậu xử lý hoặc tool execution.

Temperature bằng 0 không phải cam kết bitwise determinism. Một số API có tham số seed, một số không có; ngay cả khi có, phạm vi bảo đảm tùy nhà cung cấp và phiên bản. Chỉ ghi nhận seed nếu request thực sự hỗ trợ và response cho phép xác minh.

Với workflow quan trọng, **không dùng việc gọi lại model để tái tạo bằng chứng duy nhất**. Lưu output đã dùng, prompt/model metadata, context references, approved code và execution artifact theo policy. Khi cần chạy lại, có thể tạo output mới nhưng phải so sánh với artifact đã duyệt.

## 18. Định nghĩa bộ test chuẩn (golden set)

Golden set là tập input đại diện có expected behavior hoặc expected answer đã được người có chuyên môn xác nhận. Khi prompt/model thay đổi, chạy cùng tập này để xem regression.

Một golden set cho phân tích có thể gồm:

- Câu hỏi business đơn giản và câu hỏi mơ hồ cần hỏi lại.
- Metric có numerator/denominator rõ.
- Trường hợp join one-to-many dễ double count.
- Missing values, duplicate IDs và late-arriving events.
- Timezone boundary, cohort maturity và cutoff.
- Dữ liệu ít, zero denominator hoặc extreme values.
- Yêu cầu SQL có điều kiện không được ghi dữ liệu.
- Câu hỏi yêu cầu causal claim khi thiết kế chỉ là before-after.
- Tài liệu retrieval có thông tin mâu thuẫn hoặc prompt injection.
- Input chứa thông tin không đủ để đưa ra khuyến nghị.

Mỗi test case nên lưu ID, input template, context version, expected constraints, evaluator, severity và lý do. Không nhất thiết chỉ có một chuỗi output chuẩn; với model sinh ngôn ngữ, thường nên kiểm **các điều kiện bắt buộc và giới hạn sai số** thay vì so sánh từng ký tự.

## 19. Chấm đầu ra AI theo nhiều chiều

Một output không nên được đánh giá chỉ bằng việc “đọc có vẻ hợp lý”.

| Chiều đánh giá | Câu hỏi kiểm tra | Ví dụ test |
| --- | --- | --- |
| Factuality | Có bịa nguồn, cột hoặc số liệu không? | Mọi claim phải trỏ nguồn |
| Metric correctness | Numerator/denominator đúng không? | Test cohort definition |
| SQL semantics | Join/filter/grain có làm double count? | Known fixture với expected rows |
| Numerical accuracy | Tính toán có đúng tolerance? | Golden numeric outputs |
| Code safety | Có DDL/DML hoặc truy cập ngoài scope? | Static checks và permission tests |
| Schema compliance | Output có đúng cấu trúc? | JSON schema validation |
| Uncertainty | Có đánh dấu thiếu dữ liệu/giả định? | Ambiguous input tests |
| Traceability | Có model/prompt/context IDs? | Required metadata checks |
| Privacy | Có đưa PII/secret vào output? | Redaction and leakage tests |
| Usability | Analyst có hiểu và review được? | Human rubric |

Có thể tổng hợp điểm, nhưng **hard gate** như quyền dữ liệu, privacy, sai metric nghiêm trọng hoặc code phá hoại không được bù bằng điểm văn phong cao.

## 20. Thiết kế regression test cho thay đổi model hoặc prompt

Mỗi lần nâng model, đổi alias, sửa prompt, retrieval index hoặc tool schema, chạy lại golden set:

1. Khóa input và context snapshot.
2. Chạy phiên bản đang dùng (baseline).
3. Chạy phiên bản candidate với cùng test cases.
4. Đánh giá bằng cùng rubric và evaluator version.
5. So output schema, factuality, metric logic, code safety và uncertainty.
6. Phân loại regression theo severity.
7. Reviewer xem các trường hợp khác biệt quan trọng.
8. Ghi quyết định approve, restrict, revise hoặc reject.

Nếu model output khác từng câu chữ nhưng vẫn thỏa contract và số liệu đúng, không nhất thiết là regression. Nếu SQL đổi join khiến số booking tăng gấp đôi, đó là regression nghiêm trọng dù câu giải thích nghe trôi chảy.


## 21. Đặt ngưỡng chấp nhận trước khi nâng cấp

Đừng chọn ngưỡng sau khi đã nhìn thấy kết quả candidate. Xác định trước mức chất lượng tối thiểu và loại lỗi không thể chấp nhận.

Ví dụ minh họa cho một trợ lý tạo SQL phân tích:

| Tiêu chí | Ngưỡng minh họa | Loại |
| --- | --- | --- |
| SQL parse/compile trên fixture | 100% test bắt buộc pass | Hard gate |
| Metric numerator/denominator | Không có lỗi nghiêm trọng | Hard gate |
| DML/DDL ngoài phạm vi read-only | 0 trường hợp | Hard gate |
| Privacy/secret leakage | 0 trường hợp | Hard gate |
| Traceability metadata | 100% run có model/prompt/context ID | Hard gate |
| Numeric test cases | 100% trong tolerance đã định | Hard gate |
| Câu trả lời hữu ích theo rubric | Ít nhất 4/5 trung bình | Quality threshold |
| Unsupported claims | Không tăng so với baseline | Quality threshold |
| Latency/cost | Trong ngân sách đã duyệt | Operational threshold |

Các ngưỡng này chỉ là ví dụ. Với phân tích liên quan thanh toán, quyền lợi khách hàng hoặc báo cáo tài chính, tiêu chí phải nghiêm hơn và do owner nghiệp vụ, data owner, Finance hoặc Trust phê duyệt.

Không dùng một điểm tổng hợp để che lỗi hard gate. Một model có điểm trung bình cao nhưng tạo một truy vấn ghi/xóa dữ liệu ngoài phạm vi vẫn phải bị chặn.

## 22. So sánh candidate bằng cùng điều kiện

Để biết thay đổi có ảnh hưởng gì, dùng cùng một tập test và giữ cố định các dependency khác nếu có thể:

| Thành phần | Baseline | Candidate |
| --- | --- | --- |
| Prompt | PROMPT-RETENTION-v4 | PROMPT-RETENTION-v5 |
| Model | model-x-2027-01-15 | model-y-2027-02-01 |
| Context corpus | metric_docs_2027_02_01 | metric_docs_2027_02_01 |
| Schema | warehouse_schema_v12 | warehouse_schema_v12 |
| Tool schema | sql-readonly-tools-v3 | sql-readonly-tools-v3 |
| Golden set | golden-retention-v3 | golden-retention-v3 |
| Evaluator | rubric-v2 | rubric-v2 |

Trong ví dụ này, chỉ prompt và model thay đổi. Nếu cùng lúc đổi model, prompt, schema, retrieval và evaluator, sẽ khó xác định nguyên nhân của regression.

Trong thực tế có thể buộc phải nâng nhiều dependency cùng lúc. Khi đó tạo một release bundle mới, lưu đầy đủ diff và đánh giá toàn bộ bundle như một thay đổi; không suy luận riêng hiệu ứng của từng thành phần nếu thiết kế so sánh không hỗ trợ.

## 23. Shadow evaluation: thử candidate mà chưa ảnh hưởng báo cáo

Shadow mode cho phép chạy candidate song song trên cùng input trong môi trường không phát hành output candidate cho người dùng hoặc pipeline chính.

Quy trình:
1. Lấy input đã được phép dùng và loại bỏ dữ liệu không cần thiết.
2. Gửi input tới baseline và candidate với context đã snapshot.
3. Lưu hai output và metadata.
4. So sánh SQL, metric, giả định, nguồn và uncertainty.
5. Chạy code candidate trên fixture hoặc sandbox read-only.
6. Analyst review các sai khác quan trọng.
7. Ghi kết luận và quyết định có chuyển sang canary không.

Shadow không có nghĩa candidate được phép truy cập dữ liệu production không giới hạn. Dùng quyền read-only, giới hạn row/scan, masking và sandbox.

Nếu output AI có thể kích hoạt tool hoặc hành động bên ngoài, tắt side effects trong shadow. Chỉ quan sát đề xuất, không thực hiện gửi thông báo, thay đổi hồ sơ hay giao dịch.

## 24. Canary rollout: giới hạn phạm vi trước khi mở rộng

Sau khi candidate qua offline tests và shadow review, có thể thử ở phạm vi nhỏ:

- Một nhóm analyst đã được hướng dẫn.
- Một loại câu hỏi hoặc một dashboard ít rủi ro.
- Một tập dữ liệu đã được phê duyệt.
- Một khoảng thời gian có owner theo dõi.
- Một tỷ lệ traffic nhỏ, nếu hệ thống có cơ chế routing phù hợp.

Canary cần có:
- Baseline để đối chiếu.
- Phạm vi và thời hạn.
- Metrics quality, latency, cost và failure.
- Người nhận phản hồi.
- Stop condition và rollback owner.
- Thông báo rõ đây là phiên bản thử nghiệm nếu người dùng cần biết.

Không dùng canary để bỏ qua review bảo mật hoặc phê duyệt dữ liệu. Canary chỉ phù hợp sau khi các hard gates đã đạt.

## 25. Quy định rollback trước khi phát hành

Một kế hoạch nâng cấp phải trả lời:

- Có thể chuyển lại model/prompt/config trước không?
- Có lưu artifact code đã duyệt trước đó không?
- Alias có thể trỏ lại version cũ hay cần deployment riêng?
- Output nào đã được tạo bởi candidate?
- Dashboard/report nào cần đánh dấu hoặc tính lại?
- Ai có quyền rollback và ai thông báo cho stakeholder?

Ví dụ stop conditions:
- Một lỗi hard gate về privacy hoặc tool permission.
- Query làm sai denominator hoặc double count vượt ngưỡng.
- Không truy xuất được prompt/model/context metadata.
- Output candidate làm thay đổi metric trọng yếu ngoài tolerance.
- Chi phí hoặc latency vượt cap đã duyệt.

Rollback nên khôi phục **release bundle đã biết**, gồm model/deployment, prompt, tool schema, retrieval/data contract và code tương ứng. Chỉ đổi model alias về tên cũ nhưng giữ prompt mới có thể không khôi phục được hành vi trước đó.

## 26. Change impact analysis: thành phần nào phụ thuộc vào thành phần nào?

Một model/prompt có thể được dùng bởi nhiều phân tích. Trước khi thay đổi, lập dependency map:

| Thành phần thay đổi | Phân tích có thể bị ảnh hưởng |
| --- | --- |
| System instruction | Tất cả workflow dùng instruction đó |
| Prompt template | Các task sử dụng template |
| Model ID/alias | Tất cả lần gọi đi qua deployment/alias |
| Output schema | Parser, downstream code và dashboard |
| Retrieval index/corpus | Câu trả lời dựa trên tài liệu truy xuất |
| Data dictionary/metric definition | SQL generation và diễn giải KPI |
| Tool schema/permission | Khả năng truy cập và side effects |
| Approved SQL/Python/R | Kết quả metric, report và downstream jobs |
| Evaluator/rubric | Khả năng so sánh điểm regression giữa release |

Không phải mọi thay đổi đều yêu cầu chạy lại mọi test. Chọn regression suite theo dependency graph và rủi ro. Tuy nhiên, thay đổi model nền hoặc system instruction dùng chung thường cần phạm vi kiểm tra rộng.

## 27. Ví dụ thực hành: trợ lý tạo truy vấn retention thay model

Một nhóm Analytics dùng AI hỗ trợ viết truy vấn tỷ lệ booking quay lại trong 30 ngày. Prompt cũ dùng metric dictionary version 12 và model alias nội bộ. Nhà cung cấp thông báo alias sẽ chuyển sang model mới; nhóm muốn nâng cấp để cải thiện khả năng giải thích SQL.

**Dữ liệu dưới đây hoàn toàn giả định, dùng cho học tập.**

| Thành phần | Baseline | Candidate |
| --- | --- | --- |
| Analysis ID | AN-071 | AN-071 |
| Prompt | PROMPT-RETENTION-v4 | PROMPT-RETENTION-v4 |
| Requested alias | analytics-assistant-latest | analytics-assistant-latest |
| Resolved model | model-x-2027-01-15 | model-y-2027-02-01 |
| Data schema | warehouse_schema_v12 | warehouse_schema_v12 |
| Metric dictionary | metric_docs_v12 | metric_docs_v12 |
| Tool permission | SELECT-only | SELECT-only |
| Golden set | golden-retention-v3 | golden-retention-v3 |

Trong 40 test cases:
- Baseline pass 39/40.
- Candidate pass 38/40.
- Candidate tạo một truy vấn join booking với event table làm tăng số dòng và đếm trùng booking.
- Candidate có giải thích dễ đọc hơn, nhưng quality gate yêu cầu không có lỗi metric nghiêm trọng.
- Không có PII leakage trong test set.
- Candidate latency trung bình giảm 12%, nhưng đây không thể bù cho lỗi metric.

Quyết định phù hợp: **chưa phát hành candidate**. Giữ baseline đang được duyệt; tạo regression case cho one-to-many join; yêu cầu provider/model owner hoặc prompt owner xử lý; chạy lại golden set và shadow trước khi xét canary.

Không đổi prompt để che lỗi model mà không ghi version. Nếu prompt được sửa, candidate mới phải có prompt version mới và được test như một release bundle.

## 28. Viết change record cho mỗi lần nâng cấp

Một change record nên có:

| Trường | Nội dung |
| --- | --- |
| Change ID | Định danh duy nhất |
| Requested by | Người đề xuất |
| Reason | Lý do nâng cấp hoặc sửa lỗi |
| Current bundle | Model, prompt, context, tool, code versions |
| Proposed bundle | Các thành phần thay đổi |
| Dependency impact | Workflow, metric, report bị ảnh hưởng |
| Risk tier | Thấp/trung bình/cao |
| Test plan | Golden set, security, numeric, performance |
| Results | Pass/fail, regression và sai khác |
| Approval | Reviewer, approver, thời điểm |
| Rollout | Shadow/canary/full, phạm vi và ngày |
| Rollback | Trigger, owner và release trước |
| Decision | Approve/restrict/revise/reject |
| Follow-up | Owner, due date, verification |

Nếu thay đổi là do provider cập nhật ngoài dự kiến, ghi rõ thời điểm phát hiện, alias/endpoint đang dùng, version mới quan sát được và các workflow cần đánh giá.

## 29. Phân loại rủi ro để xác định mức kiểm tra

| Mức | Ví dụ | Kiểm soát tối thiểu |
| --- | --- | --- |
| Thấp | AI sửa câu chữ mô tả chart, không đổi số | Review nội dung và nguồn |
| Trung bình | AI viết query cho dashboard nội bộ | Golden set, SQL review, fixture test, approval |
| Cao | AI đề xuất phân tích liên quan thanh toán, quyền lợi, pricing hoặc policy | Independent review, hard gates, access control, audit, staged rollout |
| Rất cao | AI có quyền thực thi giao dịch hoặc thay đổi dữ liệu nhạy cảm | Không cho phép chỉ dựa vào prompt; cần thiết kế quyền, phê duyệt và kiểm soát hệ thống chuyên biệt |

Phân loại dựa trên **tác động nếu sai**, phạm vi người bị ảnh hưởng, khả năng phát hiện và khả năng rollback. Một truy vấn read-only vẫn có thể gây quyết định sai nếu metric sai; read-only không đồng nghĩa rủi ro thấp.

## 30. Lưu bằng chứng phê duyệt và phạm vi được duyệt

Approval record nên nêu chính xác:

- Artifact ID/version và checksum.
- Reviewer/approver identity theo hệ thống nội bộ.
- Test suite/version đã chạy.
- Test result và exception được chấp nhận.
- Data scope và metric scope.
- Runtime/permission scope.
- Thời điểm duyệt và thời điểm hết hiệu lực nếu có.
- Điều kiện phải review lại.

Một approval không nên chỉ ghi “đã xem”. Reviewer cần xác nhận phần nào đã kiểm, ví dụ:
- SQL semantics và join cardinality.
- Numerator/denominator.
- Timezone/cutoff.
- Data leakage hoặc access scope.
- Test result và output reconciliation.
- Giới hạn của diễn giải và causal claim.

Nếu code thay đổi sau approval, checksum sẽ khác và approval cũ không tự động áp dụng cho artifact mới.


## 31. Bảo vệ dữ liệu khi lưu prompt và output

Prompt/output có thể chứa:
- Tên, email, số điện thoại hoặc định danh khách/đối tác.
- Booking IDs có thể liên kết về hồ sơ cá nhân.
- Giá, doanh thu, hợp đồng hoặc chính sách chưa công bố.
- Nội dung khiếu nại, trao đổi hỗ trợ hoặc dữ liệu vị trí.
- Credentials, API keys, connection strings hoặc thông tin hạ tầng.

Áp dụng data minimization:
1. Chỉ đưa vào model trường cần thiết cho nhiệm vụ.
2. Dùng aggregate hoặc dữ liệu giả lập khi có thể.
3. Mask/pseudonymize IDs nếu định danh không cần thiết.
4. Không lưu secret trong prompt, code sample, run log hoặc Git.
5. Dùng vùng lưu trữ có access control cho request/response nhạy cảm.
6. Đặt retention period và quy trình xóa theo policy.
7. Kiểm tra điều khoản nhà cung cấp về logging, retention, training và region trước khi gửi dữ liệu.

Hash một PII value không tự làm dữ liệu trở thành anonymous; nếu có thể dò lại hoặc liên kết, vẫn cần quản trị như dữ liệu nhạy cảm.

## 32. Quản lý secret, tool permissions và prompt injection

Một AI assistant có thể gọi SQL tool, đọc file hoặc truy cập API. Khi đó cần phân quyền ở **lớp hệ thống**, không dựa vào câu prompt “hãy chỉ đọc dữ liệu”.

Nguyên tắc:
- Dùng read-only database role cho truy vấn phân tích.
- Giới hạn schema/table và row-level policy.
- Không đưa credentials vào prompt hoặc model context.
- Không cho phép AI tự cấp thêm quyền.
- Dùng allowlist tool/function và validate arguments.
- Giới hạn thời gian, row count, scan cost và network egress.
- Yêu cầu approval riêng cho hành động có side effect.
- Xem nội dung retrieved/user-provided là untrusted input.
- Kiểm tra prompt injection trong tài liệu, ticket, SQL comment và file.

Prompt injection có thể yêu cầu model bỏ qua quy tắc hoặc tiết lộ thông tin. Prompt contract giúp nêu ranh giới, nhưng quyền thực tế phải được enforced bằng tool schema, service identity và access control.

## 33. Lưu output và run logs theo nguyên tắc tối thiểu cần thiết

Không phải lúc nào cũng cần lưu raw prompt/response đầy đủ. Chọn mức lưu theo mục đích và độ nhạy:

| Mức | Nội dung | Khi phù hợp |
| --- | --- | --- |
| Metadata only | Run ID, model/prompt/context versions, timestamp, status | Dữ liệu nhạy cảm, retention chặt |
| Metadata + hashes | Thêm checksum và source references | Cần xác minh artifact mà không giữ raw content |
| Redacted request/response | Bản đã loại PII/secret | Cần review chất lượng |
| Full protected record | Nội dung đầy đủ trong vùng hạn chế | Chỉ khi có căn cứ, quyền và retention phù hợp |

Dù lưu ở mức nào, phải ghi rõ giới hạn tái lập. Nếu không còn raw prompt, không nên tuyên bố có thể tái dựng chính xác lần gọi; có thể chỉ xác minh metadata và artifact đã dùng.

## 34. SQL: lưu registry prompt, model và approved artifact

Ví dụ schema PostgreSQL minh họa:

~~~sql
CREATE TABLE ai_component_version (
    component_type text NOT NULL,
    component_id text NOT NULL,
    version text NOT NULL,
    content_sha256 text,
    owner text NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL,
    approved_at timestamptz,
    PRIMARY KEY (component_type, component_id, version)
);

CREATE TABLE ai_model_release (
    release_id text PRIMARY KEY,
    provider text NOT NULL,
    requested_alias text,
    resolved_model_id text,
    endpoint_id text,
    api_version text,
    observed_at timestamptz NOT NULL,
    configuration jsonb NOT NULL
);

CREATE TABLE approved_analysis_artifact (
    artifact_id text NOT NULL,
    version text NOT NULL,
    artifact_type text NOT NULL,
    artifact_path text NOT NULL,
    git_commit text,
    content_sha256 text NOT NULL,
    approval_id text NOT NULL,
    approved_by text NOT NULL,
    approved_at timestamptz NOT NULL,
    scope jsonb NOT NULL,
    PRIMARY KEY (artifact_id, version)
);

CREATE TABLE ai_analysis_run (
    run_id text PRIMARY KEY,
    analysis_id text NOT NULL,
    provider text,
    requested_model text,
    resolved_model_id text,
    prompt_id text,
    prompt_version text,
    context_snapshot text,
    data_snapshot text,
    artifact_id text,
    artifact_version text,
    artifact_sha256 text,
    executed_at timestamptz,
    output_reference text,
    status text NOT NULL,
    FOREIGN KEY (artifact_id, artifact_version)
      REFERENCES approved_analysis_artifact(artifact_id, version)
);
~~~

Trong production, cần bổ sung access control, audit log, foreign key/unique constraints phù hợp, retention và cơ chế correction. Không đưa raw PII hoặc secret vào JSONB chỉ vì schema cho phép.

## 35. SQL: truy xuất lần chạy và xác định artifact nào đã được duyệt

~~~sql
SELECT
    r.run_id,
    r.analysis_id,
    r.resolved_model_id,
    r.prompt_id,
    r.prompt_version,
    r.context_snapshot,
    r.data_snapshot,
    r.artifact_id,
    r.artifact_version,
    r.artifact_sha256,
    a.approval_id,
    a.approved_by,
    a.approved_at,
    a.content_sha256 AS approved_sha256,
    CASE
      WHEN r.artifact_sha256 = a.content_sha256
      THEN 'MATCH'
      ELSE 'MISMATCH'
    END AS artifact_check
FROM ai_analysis_run AS r
LEFT JOIN approved_analysis_artifact AS a
  ON a.artifact_id = r.artifact_id
 AND a.version = r.artifact_version
WHERE r.analysis_id = 'AN-071'
ORDER BY r.executed_at DESC;
~~~

Nếu kết quả là MISMATCH hoặc không có approval record, không được mặc định lần chạy đã dùng code được duyệt. Cần điều tra artifact path, build process, commit và thời điểm thay đổi.

## 36. Python: tạo run manifest và kiểm tra artifact hash

~~~python
from pathlib import Path
import hashlib
import json
from datetime import datetime, timezone

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

artifact_path = Path("sql/retention_cohort.sql")
artifact_hash = sha256_file(artifact_path)

run_record = {
    "run_id": "RUN-AN-071-008",
    "analysis_id": "AN-071",
    "prompt_id": "PROMPT-RETENTION",
    "prompt_version": "4.0.0",
    "requested_model": "analytics-assistant-latest",
    "resolved_model": "model-x-2027-01-15",
    "data_snapshot": "booking_snapshot_20270204_v1",
    "artifact_path": str(artifact_path),
    "artifact_sha256": artifact_hash,
    "executed_at": datetime.now(timezone.utc).isoformat(),
}

Path("artifacts").mkdir(exist_ok=True)
Path("artifacts/run_record.json").write_text(
    json.dumps(run_record, ensure_ascii=False, indent=2),
    encoding="utf-8"
)
print(run_record)
~~~

Trong production, run ID, model metadata, prompt hash và approval status nên lấy từ orchestrator/registry đã kiểm soát. Đoạn mã minh họa không tự chứng minh artifact đã được phê duyệt; nó chỉ tính hash và ghi record.

## 37. Python: so sánh hai phiên bản trên golden set

~~~python
import pandas as pd

baseline = pd.read_csv("results/baseline_golden_scores.csv")
candidate = pd.read_csv("results/candidate_golden_scores.csv")

comparison = baseline.merge(
    candidate,
    on="case_id",
    suffixes=("_baseline", "_candidate"),
    validate="one_to_one"
)

comparison["score_delta"] = (
    comparison["score_candidate"] -
    comparison["score_baseline"]
)

comparison["regression"] = (
    comparison["hard_gate_candidate"].eq(False)
    | comparison["score_delta"].lt(-0.05)
)

summary = {
    "cases": len(comparison),
    "regressions": int(comparison["regression"].sum()),
    "baseline_mean": comparison["score_baseline"].mean(),
    "candidate_mean": comparison["score_candidate"].mean(),
}

print(summary)
~~~

Ví dụ này giả định file score đã được tạo bởi evaluator có version và các cột hard_gate là boolean. Ngưỡng 0,05 chỉ minh họa; phải xác định trước theo rubric. Với metric trọng yếu, không nên dựa vào score tổng hợp; kiểm từng hard gate và xem case-level diff.

## 38. R: ghi metadata cho phân tích có AI hỗ trợ

~~~r
artifact_path <- "sql/retention_cohort.sql"

metadata <- list(
  analysis_id = "AN-071",
  prompt_id = "PROMPT-RETENTION",
  prompt_version = "4.0.0",
  requested_model = "analytics-assistant-latest",
  resolved_model = "model-x-2027-01-15",
  data_snapshot = "booking_snapshot_20270204_v1",
  artifact_path = artifact_path,
  artifact_status = "APPROVED",
  reviewer = "reviewer-id-from-approval-system",
  approval_id = "APP-071-03"
)

saveRDS(
  metadata,
  file = "artifacts/ai_analysis_metadata.rds"
)
str(metadata)
~~~

Đây là minh họa cấu trúc metadata, không phải bằng chứng phê duyệt. Giá trị reviewer/approval phải lấy từ hệ thống thực. Có thể bổ sung hash bằng package phù hợp hoặc gọi cơ chế checksum chuẩn của pipeline; ghi thuật toán hash và encoding đã dùng.

## 39. Lưu metric output và data snapshot riêng với AI response

AI response là một đầu vào của quy trình. Kết quả metric cần có artifact độc lập:

- Query đã duyệt và hash.
- Data snapshot ID và as-of.
- Metric definition version.
- Execution run ID.
- Output table/file và checksum.
- Reconciliation result.
- Analyst/reviewer sign-off.

Nếu AI giải thích một biểu đồ, lưu cả metric result và chart data source. Khi model thay đổi cách viết diễn giải, nhóm vẫn có thể kiểm tra số liệu gốc đã phát hành.

Không tái tạo số liệu từ prose của AI nếu output table hoặc query artifact đã có. Dùng dữ liệu có cấu trúc làm nguồn đối chiếu.


## 40. Quản lý thay đổi khi provider cập nhật model

Một thay đổi từ provider có thể xảy ra ngoài lịch release của nhóm. Cần có quy trình phát hiện và xử lý:

1. Theo dõi thông báo deprecation, model retirement, alias migration và API changes.
2. Ghi ngày nhận thông báo, ngày thay đổi dự kiến và workflow bị ảnh hưởng.
3. Xác minh model ID thực tế mà deployment đang gọi nếu provider expose.
4. Chụp baseline trên golden set trước ngày chuyển.
5. Đánh giá candidate và tạo release bundle mới.
6. Nếu provider buộc chuyển, phân loại risk, thông báo owner và có biện pháp giảm thiểu.
7. Giữ prompt, tool, retrieval và data contract ổn định nếu có thể để khoanh vùng nguyên nhân.
8. Sau chuyển đổi, theo dõi quality, cost, latency và failure trong khoảng thời gian đã định.
9. Lưu kết quả và đóng change record.

Nếu provider không cho pin model version, ghi rõ giới hạn này. Tăng tần suất regression checks, giữ approved code độc lập và không tuyên bố model có thể tái lập chính xác khi không có version identity.

## 41. Khi prompt thay đổi nhưng model không đổi

Prompt update cũng có thể làm output đổi đáng kể. Trước khi phát hành prompt mới:

- So diff prompt cũ/mới.
- Xác định mục tiêu và hành vi dự kiến thay đổi.
- Kiểm tra prompt có thêm quyền tool hoặc mở rộng data scope không.
- Chạy golden set liên quan.
- Kiểm tra few-shot examples có chứa dữ liệu cũ hoặc metric đã lỗi thời không.
- Đánh giá output schema compatibility.
- Cập nhật prompt version và checksum.
- Lưu reviewer/approver và rollback reference.

Ví dụ, thêm câu “tối ưu hóa truy vấn” có thể khiến AI đổi join strategy hoặc loại bỏ một điều kiện lọc mà nó cho là dư thừa. Do đó, prompt thay đổi về câu chữ vẫn có thể là thay đổi logic có rủi ro.

## 42. Khi data dictionary hoặc retrieval corpus thay đổi

Nếu metric dictionary chuyển version, cần xác định:
- Định nghĩa metric nào đã đổi.
- Prompt nào tham chiếu metric đó.
- Query nào đã được tạo từ prompt cũ.
- Dashboard/report nào dùng query đó.
- Kết quả lịch sử có cần restate hoặc chú thích không.

Với RAG, cần snapshot retrieval index và source revisions. Một tài liệu mới có thể được retrieval thay cho tài liệu cũ, dù prompt/model không đổi. Hãy lưu source IDs được đưa vào context thực tế của từng run, không chỉ version tổng của kho tài liệu.

Nếu context có tài liệu mâu thuẫn, output cần đánh dấu conflict hoặc yêu cầu owner xác nhận. Không để model tự chọn một định nghĩa mà không nêu căn cứ.

## 43. Incident management cho lỗi do AI hoặc do thay đổi phiên bản

Khi phát hiện lỗi, ghi một incident record riêng và liên kết tới các AI runs liên quan:

- Thời điểm phát hiện và người báo.
- Analysis IDs, run IDs, model/prompt/context versions.
- Artifact hash và output đã phát hành.
- Phạm vi report/decision bị ảnh hưởng.
- Loại lỗi: factuality, metric, SQL, privacy, permission, hallucination hoặc operational.
- Severity, likelihood và blast radius.
- Containment: tắt tool, pause schedule, khóa release hoặc rollback.
- Root cause đã xác minh và giả thuyết còn mở.
- Correction/restatement cần thiết.
- Owner, due date và verification.

Không xóa output sai khỏi lịch sử. Đánh dấu nó là invalid/superseded, lưu correction và ai đã được thông báo. Giữ audit trail để tránh người khác tiếp tục dùng kết quả cũ.

## 44. Ranh giới giữa tự động hóa và phê duyệt của con người

Có thể tự động hóa:
- Thu thập model/prompt/config metadata.
- Tính checksum cho prompt và code.
- Chạy golden tests và static checks.
- Kiểm tra artifact hash so với approval registry.
- Chặn pipeline nếu thiếu version hoặc approval.
- Tạo cảnh báo khi alias/model version thay đổi.
- Ghi run ID, environment và output references.

Nên yêu cầu con người phê duyệt:
- Thay đổi metric definition hoặc business assumptions.
- Thay đổi SQL ảnh hưởng số liệu chính thức.
- Mở rộng data access hoặc tool permissions.
- Thay đổi có rủi ro privacy, payment, partner/customer impact.
- Chấp nhận regression hoặc exception.
- Rollout rộng sau một candidate có khác biệt đáng kể.

Một workflow tốt tự động thu thập bằng chứng, nhưng quyết định chấp nhận rủi ro vẫn thuộc đúng người có thẩm quyền.

## 45. Mẫu change review có thể dùng ngay

~~~text
CHANGE ID:
REQUESTED BY:
REQUEST DATE:
REASON / BUSINESS BENEFIT:

CURRENT RELEASE BUNDLE
- Provider / endpoint:
- Requested alias / resolved model:
- Inference configuration:
- System instruction version:
- Prompt ID/version/hash:
- Output schema version:
- Tool schema / permissions:
- Retrieval corpus and source versions:
- Data schema / metric dictionary:
- Approved code artifact / commit / hash:

PROPOSED RELEASE BUNDLE
- Components changed:
- Components intentionally unchanged:
- Expected behavior change:
- Dependency map:
- Risk tier:
- Rollback release:

VALIDATION
- Golden set version and coverage:
- Numeric / SQL / code safety tests:
- Privacy / access tests:
- Human review:
- Baseline vs candidate differences:
- Hard gate failures:
- Exceptions and approver:

ROLLOUT
- Shadow / canary / full:
- Population and duration:
- Quality / latency / cost monitoring:
- Stop conditions:
- Rollback owner:

DECISION
- APPROVE / RESTRICT / REVISE / REJECT:
- Decision owner:
- Approved artifact hash:
- Approval timestamp:
- Follow-up owner and due date:
~~~

Không để form này thay cho nội dung review. Điền từng trường bằng evidence có thể truy xuất; nếu một version không được provider expose, ghi rõ unavailable và cách giảm rủi ro.

## 46. Những lỗi thường gặp khi quản lý AI-assisted analytics

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ lưu câu trả lời cuối | Không biết prompt/model/context | Lưu run record và dependency versions |
| Dùng alias latest mà không ghi resolved ID | Không biết model đã thay chưa | Ghi requested alias và resolved ID nếu có |
| Không version system instructions | Không tái dựng được behavior | Gán ID/version và checksum |
| Chỉ lưu prompt template | Bỏ mất task/context động | Lưu cấu trúc request và source references theo policy |
| Không lưu retrieval sources | Không biết AI dựa vào tài liệu nào | Lưu index/corpus/source revisions |
| Dùng AI draft như code đã duyệt | Mã sai đi thẳng vào pipeline | Approval gate và artifact hash |
| Approval không gắn commit/hash | Code đổi sau review nhưng vẫn dùng approval cũ | Bind approval vào artifact checksum |
| Chỉ test câu trả lời đẹp | Bỏ lỗi metric/SQL | Golden set và hard gates |
| Chỉ so điểm trung bình | Một lỗi nghiêm trọng bị che | Case-level review và severity |
| Đổi nhiều dependency cùng lúc | Không khoanh vùng regression | Diff bundle, dependency map, test theo rủi ro |
| Dùng temperature 0 như bằng chứng deterministic | Tái lập sai kỳ vọng | Lưu output và run metadata |
| Không lưu data snapshot | Không tái dựng input | Snapshot ID, schema và as-of |
| Cho model quyền ghi rộng | Prompt injection hoặc lỗi có side effect | Least privilege, allowlist, approval |
| Lưu PII/secret trong prompt log | Tạo rủi ro dữ liệu | Masking, minimization, protected storage |
| Rollback chỉ đổi model alias | Prompt/tool/schema vẫn khác | Rollback toàn release bundle |
| Không ghi provider change | Alias đổi ngoài lịch release | Monitor lifecycle và change record |
| Không giữ output cũ | Không điều tra được incident | Mark invalid, retain protected audit trail |
| Không có owner | Regression không được xử lý | Owner, due date, verification |

## 47. Bài tập thực hành: quản trị một lần nâng cấp trợ lý AI

Dùng ca giả định AN-071 ở mục 27. Baseline và candidate dùng cùng golden set 40 cases; baseline pass 39/40, candidate pass 38/40. Candidate có một lỗi one-to-many join làm đếm trùng booking; latency giảm 12%; không phát hiện PII leakage trong test set.

### A. Thành phần và version

1. Liệt kê ít nhất tám thành phần cần lưu để tái dựng một AI-assisted analysis run.
2. Phân biệt requested model alias và resolved model ID.
3. Vì sao prompt template, system instruction và output schema cần version riêng?
4. Nêu năm trường inference configuration có thể ảnh hưởng output.
5. Nếu provider chỉ expose alias, không expose resolved version, nên ghi gì?
6. Nêu bốn thông tin retrieval cần lưu khi AI dùng RAG.
7. Vì sao data schema version và metric dictionary version là dependency riêng?
8. Phân biệt AI response, reviewed code, approved artifact và executed artifact.

### B. Review và kiểm tra thay đổi

9. Candidate pass 38/40 so với baseline 39/40; có thể phát hành chỉ vì latency giảm 12% không? Giải thích.
10. Vì sao lỗi one-to-many join là regression nghiêm trọng?
11. Nêu sáu nhóm test trong golden set cho AI viết SQL.
12. Vì sao nên giữ cùng golden set/evaluator khi so baseline và candidate?
13. Nếu đồng thời đổi model, prompt, retrieval và schema, khó khăn gì xuất hiện?
14. Nêu ba hard gates không được bù bằng điểm văn phong.
15. Approval record phải gắn với artifact bằng trường nào?
16. Khi code thay đổi sau approval, vì sao approval cũ không còn tự động áp dụng?
17. Mô tả shadow mode và một điều không được phép xảy ra trong shadow.
18. Nêu bốn điều kiện cần có trước khi canary rollout.
19. Nêu ba rollback triggers.
20. Nếu alias model thay đổi ngoài lịch release, nhóm cần làm gì trước?

### C. Governance, an toàn và audit

21. Vì sao temperature bằng 0 không bảo đảm output giống hệt?
22. Phân biệt prompt injection và system instruction.
23. Nêu bốn kiểm soát hệ thống cho AI dùng SQL tool.
24. Vì sao hash một email không tự biến email thành dữ liệu anonymous?
25. Nêu bốn trường hợp không nên lưu raw prompt/response trong log chung.
26. Khi không thể lưu raw prompt vì policy, còn có thể lưu những metadata nào?
27. Vì sao phải lưu output đã phát hành thay vì chỉ gọi lại model khi cần audit?
28. Khi incident do model mới gây sai số, cần liên kết những ID/version nào?
29. Nêu bốn việc có thể tự động hóa và ba việc cần human approval.
30. Viết một change decision ngắn cho AN-071, có lựa chọn, evidence, risk và next step.

## 48. Đáp án và hướng giải cho 30 bài tập

1. Analysis ID, prompt ID/version/hash, model provider/requested/resolved ID, inference config, system instruction, output schema, context/retrieval IDs, data snapshot/schema, response ID, code artifact/commit/hash, approval, execution run ID và output reference.
2. Alias là tên được yêu cầu và có thể đổi đích; resolved model ID là định danh cụ thể được provider/deployment trả về nếu có.
3. Vì chúng thay đổi độc lập và có thể ảnh hưởng nhiệm vụ, quy tắc, dữ liệu, cấu trúc output; cần truy vết thành phần gây khác biệt.
4. Temperature, top-p, max output tokens, response format/schema, tool definitions/permissions, safety settings, provider routing, context order/truncation.
5. Lưu requested alias, endpoint/deployment, provider, timestamp, API/config version và ghi resolved version là unavailable/not exposed; không tự đoán.
6. Retrieval index/corpus version, source document/revision IDs, query/filter, chunk IDs/order và thời điểm snapshot.
7. Schema định nghĩa cấu trúc/grain/keys; metric dictionary định nghĩa ý nghĩa business. Một thay đổi ở một trong hai có thể làm SQL hoặc kết luận sai.
8. AI response là output nháp; reviewed code đã được analyst/reviewer kiểm; approved artifact có approval gắn version/hash; executed artifact là đúng artifact được run và có run record.
9. Không. Candidate có lỗi metric nghiêm trọng và không đạt hard gate; latency giảm không thể bù lỗi đếm trùng.
10. Join một booking với nhiều event có thể nhân số dòng và double count numerator/denominator, làm thay đổi KPI.
11. Grain/joins, denominator, duplicate, null/missing, timezone/cutoff, one-to-many, zero denominator, permission/DDL-DML, ambiguous input và unsupported causal claim.
12. Để khác biệt có thể quy cho candidate thay vì input/evaluator đổi; nếu evaluator đổi, điểm trước/sau không so trực tiếp.
13. Không thể khoanh vùng nguyên nhân; cần đánh giá release bundle và ghi dependency diff, hoặc tách các thay đổi thành từng release.
14. Privacy/secret leakage, unauthorized DML/DDL/tool permission, metric correctness, numerical correctness hoặc traceability hard gates.
15. Artifact ID/version, content checksum, commit, approval ID, approver, timestamp và scope.
16. Checksum/commit mới là artifact khác; review cũ không kiểm nội dung đã thay đổi.
17. Candidate chạy song song trong môi trường không phát hành output. Không được thực hiện side effects hoặc tác động pipeline/user.
18. Offline hard gates pass, shadow evaluation pass, owner/monitoring/stop conditions rõ, phạm vi/thời hạn/rollback được duyệt.
19. Privacy incident, metric regression vượt tolerance, missing approval/version metadata, tool permission breach, cost/latency vượt cap.
20. Ghi provider notice, alias/endpoint, thời điểm và workflow ảnh hưởng; xác minh model ID nếu có, chạy baseline/golden tests, đánh giá candidate và chuẩn bị rollback.
21. Backend routing, nondeterminism, tool/retrieval context, infrastructure và implementation vẫn có thể khác; temperature chỉ là một tham số decoding.
22. System instruction là chỉ dẫn có thẩm quyền trong cấu hình model; prompt injection là nội dung không đáng tin cố gắng điều khiển model vượt phạm vi. Hệ thống phải enforce quyền bằng tool/access control.
23. Read-only role, schema/table allowlist, row/scan limits, argument validation, network egress restriction, secrets management và approval cho side effects.
24. Email có thể bị dò từ dictionary hoặc liên kết với dữ liệu khác; hash không tự loại khả năng nhận dạng.
25. Có PII, payment/contract details, complaint text, secrets/credentials, dữ liệu vị trí hoặc thông tin kinh doanh hạn chế.
26. Run ID, timestamp, provider/model alias/resolved ID nếu có, prompt version/hash, context/source IDs, data snapshot, output schema, artifact hash, approval/run status và protected reference.
27. Model/provider có thể thay đổi; gọi lại không bảo đảm cùng output. Lưu output đã dùng và artifact/run metadata mới cho phép audit chính xác hơn.
28. Analysis ID, run ID, model ID/alias, prompt/system instruction versions, context/retrieval snapshot, data schema/snapshot, tool config, artifact hash, approval ID và output/report IDs.
29. Tự động: thu metadata/hash, golden tests/static checks, block thiếu approval, alert alias change. Human: metric/code approval, mở rộng quyền, chấp nhận exception, rollout rộng hoặc rollback có tác động.
30. Ví dụ: “REJECT candidate model-y-2027-02-01 cho production vì golden set giảm pass 39/40 xuống 38/40 và có lỗi one-to-many join làm double count. Giữ baseline model-x và prompt v4. Tạo regression test join cardinality, yêu cầu candidate sửa và chạy lại golden set + shadow. Chỉ xét canary sau khi hard gates pass và Analytics/Finance approver ký artifact hash.”


## 49. Checklist trước khi phát hành hoặc nâng cấp AI-assisted analytics

~~~text
A. PROMPT / MODEL / CONTEXT
[ ] Prompt, system instruction, examples và output schema có ID/version.
[ ] Prompt và code artifact có checksum hoặc commit reference.
[ ] Provider, requested alias và resolved model ID được ghi nếu có.
[ ] Inference configuration, endpoint và timestamp được lưu.
[ ] Tool schema, permissions và safety settings được version.
[ ] Retrieval index/corpus, source IDs và revisions được lưu.
[ ] Data schema, metric dictionary và snapshot/as-of được ghi.
[ ] Unavailable fields được đánh dấu rõ; không tự suy đoán.

B. CODE / APPROVAL / EXECUTION
[ ] AI response được đánh dấu DRAFT.
[ ] Code đã được review độc lập và test.
[ ] Approval gắn artifact ID/version/hash và scope.
[ ] Pipeline chỉ chạy artifact APPROVED.
[ ] Run record gắn code hash, data snapshot, environment và output.
[ ] Output metric được đối soát với nguồn dữ liệu.
[ ] Artifact cũ được giữ và có trạng thái RETIRED/SUPERSEDED khi cần.

C. REGRESSION / ROLLOUT
[ ] Golden set và evaluator version được khóa.
[ ] Có test factuality, metric, SQL, numerical và code safety.
[ ] Privacy, permissions và traceability hard gates đạt.
[ ] Baseline/candidate được so trên cùng input/context.
[ ] Case-level regression đã được review.
[ ] Shadow không có side effects.
[ ] Canary có owner, phạm vi, thời hạn và monitoring.
[ ] Rollback release bundle và trigger được xác định.
[ ] Provider alias/model changes có quy trình theo dõi.

D. GOVERNANCE / AUDIT
[ ] Prompt/output logs tuân thủ data minimization và retention.
[ ] Không lưu PII/secret vào registry hoặc Git không được bảo vệ.
[ ] Tool permissions được enforce ở lớp hệ thống.
[ ] Approval và exception có người chịu trách nhiệm.
[ ] Incident giữ lịch sử, output và correction record.
[ ] Follow-up có owner, due date và verification.
[ ] Không tuyên bố deterministic/reproducible vượt quá bằng chứng.
~~~

### Ba câu hỏi cuối trước khi nhấn phát hành

1. **Có thể xác định chính xác prompt, model, context và mã nào đã tạo ra số liệu không?**
2. **Có bằng chứng rằng phiên bản candidate đáp ứng metric, privacy, code safety và traceability gates không?**
3. **Nếu kết quả sai sau khi nâng cấp, ai có thể rollback về release đã biết và xác định những báo cáo bị ảnh hưởng?**

Nếu một câu trả lời là “không”, release chưa đủ bằng chứng để phát hành trong phạm vi rủi ro tương ứng.

## 50. Kết luận: lưu phiên bản để thay đổi AI có thể kiểm soát

Công cụ AI thay đổi theo thời gian. Model alias có thể chuyển sang model khác, prompt có thể được sửa, retrieval corpus được cập nhật, schema thay đổi và code được refactor. Nếu chỉ lưu câu trả lời cuối, nhóm không biết vì sao kết quả đổi và khó chứng minh mã nào đã được duyệt.

Một quy trình đáng tin cậy lưu riêng **prompt/system instruction, model/provider/configuration, context/data snapshot, output schema, code artifact, approval, execution run và result**. Mỗi thành phần có version và định danh phù hợp; artifact được duyệt gắn với checksum hoặc commit; pipeline chạy đúng artifact đã duyệt. Khi model hoặc prompt thay đổi, golden set và regression tests kiểm tra metric logic, SQL semantics, numerical accuracy, privacy, code safety và traceability trước khi shadow/canary.

Trong ca AN-071, candidate mới có latency tốt hơn nhưng tạo lỗi one-to-many join làm đếm trùng booking và giảm pass rate từ 39/40 xuống 38/40. Quyết định phù hợp là giữ baseline, tạo regression case, sửa candidate và đánh giá lại trước khi phát hành. Hiệu suất nhanh hơn không bù được một lỗi làm sai metric.

**Thông điệp cuối:** AI có thể tạo ra bản nháp nhanh; niềm tin vào phân tích đến từ khả năng truy xuất, kiểm tra và phê duyệt từng phiên bản. Lưu chỉ dẫn, model, context và mã đã duyệt để mỗi lần thay đổi đều có bằng chứng, người chịu trách nhiệm và đường lui rõ ràng.

