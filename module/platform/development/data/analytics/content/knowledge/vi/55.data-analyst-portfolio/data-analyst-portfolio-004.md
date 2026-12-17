# Viết README mô tả câu hỏi, nguồn, cách chạy và kết quả mong đợi

## Mục tiêu của bài học

Một dự án phân tích có thể chứa notebook nhiều biểu đồ và code chạy đúng, nhưng người xem vẫn không biết dự án đang giải quyết vấn đề gì, dữ liệu lấy từ đâu, cần cài gì để chạy lại và kết quả nào cần xuất hiện. Trong **Hồ sơ năng lực Data Analyst**, README là trang đầu tiên giúp nhà tuyển dụng, reviewer hoặc đồng nghiệp hiểu dự án mà không phải mở từng file.

README tốt trả lời bốn câu hỏi trước tiên:

1. **Câu hỏi nào đang được phân tích?** Bối cảnh, mục tiêu, phạm vi và quyết định cần hỗ trợ là gì?
2. **Dữ liệu đến từ đâu?** Nguồn, quyền sử dụng, thời gian, grain, trường dữ liệu và giới hạn là gì?
3. **Chạy dự án như thế nào?** Yêu cầu môi trường, cài đặt, cấu hình, lệnh chạy và thứ tự thực hiện ra sao?
4. **Kết quả mong đợi là gì?** Những bảng/biểu đồ nào được tạo, cách đọc chỉ số và giới hạn diễn giải là gì?

README cũng là một phần của tính tái lập (reproducibility): người khác có thể hiểu, kiểm tra và chạy lại phân tích trong môi trường tương thích. Nó không thay thế code, data dictionary, báo cáo chi tiết hoặc giấy phép dữ liệu; nó chỉ dẫn người đọc tới đúng phần cần thiết.

Sau bài này, người học có thể:

- Viết problem statement và research questions có thể kiểm tra bằng dữ liệu.
- Mô tả nguồn, provenance, license, privacy, thời gian và chất lượng dữ liệu.
- Công bố metric definitions, grain, denominator và time window.
- Thiết kế cấu trúc repository dễ hiểu, không chứa secret hoặc dữ liệu nhạy cảm.
- Viết hướng dẫn cài đặt và chạy trên Windows/macOS/Linux.
- Nêu rõ artifact được sinh ra, kết quả mong đợi và cách xác minh.
- Phân biệt kết quả quan sát, giả thuyết và kết luận nhân quả.
- Tạo README ngắn gọn cho người đọc nhanh nhưng đủ chi tiết cho người muốn tái lập.

Ví dụ xuyên suốt là một dự án giả lập phân tích activation của sản phẩm SaaS. Tất cả account, event, ngày tháng và kết quả trong ví dụ đều là dữ liệu tổng hợp để học tập, không phải dữ liệu khách hàng hoặc benchmark ngành.

## 1. README phục vụ ai và ở đâu trong dự án?

### 1.1. Người đọc thường gặp

| Người đọc | Muốn biết | README cần cung cấp |
|---|---|---|
| Nhà tuyển dụng | Bạn giải quyết bài toán gì và đóng góp gì? | Tóm tắt, câu hỏi, kết quả chính, kỹ năng |
| Data Analyst khác | Có thể kiểm tra logic và tái lập không? | Nguồn, metric, cấu trúc, lệnh chạy |
| Data Engineer | Dữ liệu và pipeline phụ thuộc gì? | Schema, lineage, prerequisites, assumptions |
| Business stakeholder | Kết quả giúp quyết định nào? | Findings, caveats, recommendation |
| Reviewer/giảng viên | Phạm vi và bằng chứng có rõ không? | Method, validation, outputs, limitations |

README không cần viết theo thứ tự người làm đã thực hiện. Hãy sắp xếp theo thứ tự người đọc cần hiểu: **bài toán → dữ liệu → phương pháp → cách chạy → kết quả → giới hạn**.

### 1.2. README khác report và notebook thế nào?

| Artifact | Vai trò |
|---|---|
| `README.md` | Cửa vào dự án; giải thích mục tiêu, dữ liệu, cách chạy và kết quả |
| Notebook | Khám phá, thử nghiệm và diễn giải phân tích theo từng bước |
| SQL/Python/R source | Logic có thể chạy lại và kiểm tra |
| Data dictionary | Định nghĩa chi tiết trường dữ liệu và mã hóa |
| Report/slide | Trình bày kết quả cho quyết định cụ thể |
| `CHANGELOG.md` | Ghi thay đổi quan trọng giữa các phiên bản |
| `LICENSE` | Nêu quyền sử dụng code hoặc nội dung theo phạm vi giấy phép |

Một README có thể nhúng vài bảng hoặc hình kết quả chính, nhưng không nên trở thành bản sao toàn bộ notebook hay báo cáo. Hãy liên kết tới các artifact liên quan và nói rõ chúng được tạo bằng lệnh nào.

### 1.3. README như một hợp đồng với người đọc

Khi công bố dự án, bạn đang đưa ra một số cam kết có thể kiểm tra:

- Câu hỏi được nêu đúng với phân tích đã làm.
- Nguồn và quyền sử dụng dữ liệu được mô tả trung thực.
- Hướng dẫn chạy không bỏ qua bước bắt buộc.
- Kết quả mong đợi khớp với phiên bản code/data được chỉ định.
- Giới hạn và giả định không bị giấu.

Nếu chưa thể chia sẻ dữ liệu, hãy nói rõ điều đó và cung cấp dữ liệu mẫu tổng hợp hoặc hướng dẫn lấy dữ liệu có quyền truy cập. Không viết “clone repository là chạy được” nếu người đọc còn phải xin quyền vào kho dữ liệu nội bộ.

## 2. Bắt đầu bằng câu hỏi phân tích

### 2.1. Problem statement

Problem statement nên cho người đọc biết:

- **Bối cảnh:** sản phẩm/quy trình/nhóm kinh doanh nào?
- **Vấn đề:** điều gì chưa rõ hoặc đang cần cải thiện?
- **Đối tượng:** account, user, đơn hàng, giao dịch hay đơn vị nào được phân tích?
- **Thời gian:** dữ liệu thuộc khoảng nào, snapshot tại thời điểm nào?
- **Quyết định:** kết quả sẽ giúp ai làm gì?

Tránh viết mục tiêu mơ hồ như “khám phá dữ liệu khách hàng”. Một câu hỏi tốt có đối tượng, outcome, thời gian và phạm vi đo được.

### 2.2. Ví dụ câu hỏi cho dự án SaaS activation

**Bối cảnh giả lập:** một sản phẩm SaaS muốn hiểu khách hàng đăng ký mới có hoàn thành workflow cốt lõi trong 14 ngày đầu hay không. Nhóm Product và Customer Success cần biết tỷ lệ activation, thời gian đến giá trị đầu tiên và kênh acquisition nào cần được xem xét thêm.

**Problem statement:** “Trong cohort account đăng ký tháng 01/2026, tỷ lệ account hoàn thành core-value event trong vòng 14 ngày là bao nhiêu? Thời gian đến first value phân bố thế nào và kết quả mô tả khác nhau ra sao theo acquisition channel?”

### 2.3. Research questions và phạm vi

| ID | Câu hỏi | Phép đo | Phạm vi |
|---|---|---|---|
| RQ1 | Bao nhiêu account đạt core value trong 14 ngày? | Activation rate 14d | Account đủ 14 ngày follow-up |
| RQ2 | Mất bao lâu để đạt core value đầu tiên? | Median TTV | Account có event |
| RQ3 | Tỷ lệ activation khác nhau thế nào theo channel? | Rate theo channel | Cohort đã mature; hiển thị sample size |

**Ngoài phạm vi:**

- Không dự báo churn hoặc lifetime value.
- Không kết luận acquisition channel gây ra activation.
- Không đánh giá hiệu quả nhân quả của một chiến dịch marketing.
- Không đưa ra khuyến nghị giá hoặc thay đổi sản phẩm khi chưa có thêm bằng chứng.

Việc ghi rõ “ngoài phạm vi” giúp người đọc không diễn giải README rộng hơn những gì dự án thực sự trả lời.

### 2.4. Hypothesis và cách diễn đạt

Có thể nêu giả thuyết khám phá như “activation có thể khác nhau giữa các acquisition channel”. Không được biến giả thuyết thành kết luận trước khi phân tích.

Với mẫu nhỏ, mục tiêu chính là mô tả dữ liệu và kiểm tra pipeline. Nếu muốn kiểm định sự khác biệt, cần xác định đơn vị phân tích, phương pháp, giả định, cỡ mẫu và kế hoạch xử lý multiple comparisons. Chênh lệch tỷ lệ trong một bảng nhỏ không chứng minh tác động của channel.

## 3. Dataset minh họa và metric contract

### 3.1. Mốc thời gian

- Cohort signup: 01/01/2026 đến hết 31/01/2026.
- Snapshot dữ liệu: hết ngày 01/02/2026 theo UTC trong ví dụ.
- Activation window: khoảng nửa mở từ thời điểm signup đến trước `signup_at + 14 days`.
- Chỉ account có đủ 14 ngày follow-up tại snapshot mới nằm trong denominator.
- Grain của phân tích: một account.

Vì tất cả account trong cohort đã signup từ tháng 1 và snapshot ở đầu tháng 2, ví dụ giả định cả 8 account đều đủ 14 ngày quan sát. Trong dự án thực, điều kiện maturity phải được tính theo timestamp chính xác, không dựa vào tên tháng.

### 3.2. Dữ liệu mẫu

`accounts.csv`:

~~~csv
account_id,signup_at,acquisition_channel
A01,2026-01-01,Organic
A02,2026-01-02,Paid
A03,2026-01-03,Organic
A04,2026-01-04,Referral
A05,2026-01-05,Paid
A06,2026-01-06,Organic
A07,2026-01-07,Partner
A08,2026-01-08,Referral
~~~

`events.csv`:

~~~csv
event_id,account_id,event_name,event_at
EV01,A01,core_value_completed,2026-01-03
EV02,A02,core_value_completed,2026-01-12
EV03,A04,core_value_completed,2026-01-07
EV04,A05,core_value_completed,2026-01-20
EV05,A06,core_value_completed,2026-01-10
EV06,A08,core_value_completed,2026-01-09
~~~

A03 và A07 không có core-value event trong bảng events. Không tạo event giả để thay missing record; trước khi kết luận no activation, pipeline thực tế phải xác nhận event source đã được nạp đầy đủ tới snapshot.

### 3.3. Metric definitions

**Activation within 14 days:**

\[
Activation_{14d}=
\frac{\text{Distinct account có core-value event trong 14 ngày}}
{\text{Distinct account đủ 14 ngày follow-up}}.
\]

Một account chỉ được tính tối đa một lần ở numerator, dù có nhiều core-value events. Event hợp lệ phải thuộc account, xảy ra không sớm hơn signup và nằm trong cửa sổ 14 ngày.

**Time to first value (TTV):**

\[
TTV_i=first\_core\_value\_at_i-signup\_at_i.
\]

Median TTV chỉ tính trên account có event hợp lệ. Luôn báo kèm số account có first value và số account chưa có; median không mô tả các account chưa đạt value.

**Activation status:**

- `on_time`: có first-value event trong cửa sổ 14 ngày.
- `late`: có first-value event sau cửa sổ 14 ngày nhưng trước snapshot.
- `no_value`: không có first-value event tới snapshot, trong khi dữ liệu event đã đầy đủ.
- `not_mature`: chưa đủ 14 ngày follow-up; không nằm trong denominator.
- `data_incomplete`: nguồn event chưa đầy đủ; không gán thành `no_value`.

**Channel activation rate:** numerator và denominator được tính riêng trong từng channel. Luôn hiển thị `activated_accounts / eligible_accounts`, không chỉ hiển thị tỷ lệ.

### 3.4. Kết quả có thể suy ra từ dữ liệu mẫu

- On-time: A01, A02, A04, A06, A08 — 5 account.
- Late: A05 — 1 account (15 ngày sau signup).
- No value: A03, A07 — 2 account.
- Tổng eligible accounts: 8.

\[
Activation_{14d}=5/8=62.5\%.
\]

Sáu account có first value với TTV: 2, 10, 3, 15, 4 và 1 ngày. Sau khi sắp xếp \(1,2,3,4,10,15\):

\[
Median\ TTV=(3+4)/2=3.5\text{ ngày}.
\]

Kết quả theo channel:

| Channel | On-time / eligible | Activation 14d |
|---|---:|---:|
| Organic | 2/3 | 66,7% |
| Paid | 1/2 | 50,0% |
| Referral | 2/2 | 100,0% |
| Partner | 0/1 | 0,0% |

Các mẫu theo channel rất nhỏ. Referral 100% ở đây chỉ là 2/2 account, không phải bằng chứng channel này tốt hơn các channel khác.

## 4. Ghi nguồn dữ liệu và provenance

### 4.1. Mô tả nguồn phải đủ để kiểm tra

Với mỗi nguồn, README nên ghi:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Tên nguồn | File, API, warehouse table hay public dataset nào? |
| Publisher/owner | Ai tạo hoặc quản lý dữ liệu? |
| URL/location | Người đọc lấy nguồn ở đâu, nếu quyền cho phép? |
| Access date | Tải hoặc extract vào ngày nào? |
| Coverage | Khoảng thời gian và phạm vi địa lý/sản phẩm? |
| Grain | Một dòng đại diện cho điều gì? |
| Key | Khóa chính và khóa liên kết là gì? |
| License/terms | Có được tải, sửa, chia sẻ và công bố không? |
| Privacy | Có PII, confidential fields hoặc dữ liệu nhạy cảm không? |
| Transformations | Lọc, deduplicate, join, normalize và loại trừ gì? |
| Limitations | Missingness, sampling, tracking gaps, survivorship? |

Không chỉ ghi “data from company database” hoặc “downloaded from Kaggle”. Hãy cung cấp tên nguồn cụ thể, owner/publisher, phiên bản hoặc ngày tải và quyền sử dụng. Nếu dữ liệu nội bộ không thể công khai, nói rõ nguồn chỉ truy cập được trong môi trường được cấp quyền.

### 4.2. Source register cho ví dụ

| Source | Dùng để làm gì | Grain | Ghi chú |
|---|---|---|---|
| `accounts.csv` | Cohort, signup time, channel | Một account | Dataset tổng hợp |
| `events.csv` | First core-value event | Một event | Dataset tổng hợp; chỉ chứa event minh họa |
| `metric_contract.md` | Định nghĩa activation/TTV | Một định nghĩa/metric | Do người làm dự án viết và version hóa |

Trong portfolio thật, nếu source là dữ liệu công khai, hãy trỏ tới trang gốc và license. Nếu source là dữ liệu nội bộ đã được phê duyệt, ghi rõ dữ liệu đã được anonymize/aggregate theo quy trình nào và không đính kèm bản gốc vào repository công khai.

### 4.3. Data provenance và transformation log

Một người đọc cần biết đường đi từ nguồn tới bảng kết quả:

~~~text
Source files / warehouse extract
        |
        v
Validate schema, keys, timestamps
        |
        v
Exclude test/internal accounts
        |
        v
Deduplicate events and identify core-value event
        |
        v
Join at account grain and calculate first value
        |
        v
Apply 14-day maturity and activation rules
        |
        v
Export summary tables and figures
~~~

README nên tóm tắt các bước chính và liên kết tới SQL/script chứa logic chi tiết. Nếu một transformation làm thay đổi denominator hoặc loại bỏ nhiều dòng, phải nêu số lượng trước/sau và lý do.

### 4.4. License và quyền riêng tư

- Không đưa dữ liệu cá nhân, secret, token, credential hoặc connection string vào README.
- Không đưa dữ liệu khách hàng nội bộ lên GitHub công khai nếu chưa được phê duyệt.
- Không coi việc thay tên thành account ID là anonymization đầy đủ nếu dữ liệu vẫn có thể tái nhận dạng.
- Chỉ công bố sample tổng hợp hoặc dữ liệu đã được phép chia sẻ.
- Ghi license cho dataset và license cho code riêng biệt.
- Nếu license dữ liệu không cho phép redistribution, không đóng gói CSV vào repository; cung cấp link và hướng dẫn truy cập hợp lệ.

README phải mô tả đúng tình trạng dữ liệu. Không viết “fully anonymized” nếu chỉ mới xóa tên/email mà chưa đánh giá quasi-identifiers.

## 5. Tổ chức repository để người đọc tìm được mọi thứ

### 5.1. Cấu trúc gợi ý

~~~text
saas-activation-analysis/
├── README.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── config/
│   └── analysis.yml
├── data/
│   ├── sample/
│   │   ├── accounts.csv
│   │   └── events.csv
│   └── raw/                 # dữ liệu gốc; không commit nếu riêng tư
├── sql/
│   └── activation_summary.sql
├── src/
│   └── analyze_activation.py
├── tests/
│   └── test_metrics.py
├── outputs/
│   ├── tables/
│   └── figures/
└── docs/
    ├── data_dictionary.md
    └── metric_contract.md
~~~

Không cần tạo mọi thư mục cho một dự án nhỏ. Hãy tạo thư mục khi có nội dung thật, giữ cấu trúc nhất quán và không để nhiều bản sao cùng một kết quả ở các vị trí khác nhau.

### 5.2. Vai trò từng phần

| Path | Nội dung | Có nên commit? |
|---|---|---|
| `README.md` | Giới thiệu, nguồn, cách chạy, kết quả | Có |
| `data/sample/` | Dữ liệu nhỏ, tổng hợp hoặc được phép chia sẻ | Có nếu license cho phép |
| `data/raw/` | Extract gốc, file nhạy cảm hoặc file lớn | Thường không |
| `sql/` | Query lấy và biến đổi dữ liệu | Có, sau khi loại secret |
| `src/` | Script phân tích có thể chạy lại | Có |
| `tests/` | Kiểm tra metric, schema và invariant | Có |
| `outputs/` | Bảng/biểu đồ được sinh ra | Chọn lọc artifact cần xem |
| `config/` | Tham số không bí mật | Có |
| `.env` | Secret/credential theo môi trường | Không |
| `.env.example` | Tên biến môi trường, không có giá trị thật | Có |
| `requirements.txt` | Dependency có version | Có |
| `docs/` | Data dictionary, metric contract, notes | Có |

Nếu dữ liệu đầu vào lớn, không đưa toàn bộ vào Git chỉ để người đọc chạy thử. Cung cấp sample nhỏ đã được phép chia sẻ, link tới nguồn gốc và hướng dẫn truy cập theo license.

### 5.3. README nên có mục lục

Khi tài liệu dài, thêm mục lục liên kết tới các heading. Tên heading nên ngắn và ổn định; thay đổi heading có thể làm hỏng anchor link từ trang khác. Giữ phần tóm tắt đầu trang đủ ngắn để người đọc hiểu dự án trong vài giây.

## 6. Các phần nên có trong README

### 6.1. Project title và one-line summary

Tiêu đề nói rõ chủ đề; phần mô tả một câu nói rõ outcome và đối tượng.

Ví dụ:

> **SaaS Activation Analysis** — Đo tỷ lệ account hoàn thành workflow cốt lõi trong 14 ngày đầu và mô tả time-to-first-value theo acquisition channel.

Tránh tiêu đề chung chung như “Data Analysis Project”, “My Portfolio” hoặc “Final Assignment”.

### 6.2. Executive summary

Viết 2–4 câu:

- Câu hỏi chính.
- Dataset và khoảng thời gian.
- Phương pháp ở mức cao.
- Một kết quả chính cùng giới hạn quan trọng.

Ví dụ: “Dự án mô tả activation của 8 account đăng ký trong tháng 01/2026 bằng event-level data tổng hợp. Activation trong 14 ngày là 5/8 (62,5%); median TTV của 6 account có first-value event là 3,5 ngày. Mẫu nhỏ chỉ dùng minh họa pipeline, không dùng để xếp hạng acquisition channel.”

Không viết kết quả trước khi phân tích xong. Nếu README là template, để placeholder rõ ràng như [điền kết quả sau khi chạy], không bịa số.

### 6.3. Business question, objective và scope

Nêu:

- Bối cảnh và stakeholder.
- Research questions.
- Unit of analysis/grain.
- Cohort/time range/snapshot.
- Metric chính và metric phụ.
- Inclusion/exclusion.
- Non-goals.

Nếu dự án trả lời nhiều câu hỏi, đánh số RQ1/RQ2/RQ3 và liên kết từng câu hỏi với output tương ứng.

### 6.4. Data sources và data dictionary

Với mỗi source, nêu publisher/owner, URL hoặc cách truy cập, ngày lấy, license, thời gian bao phủ, grain và giới hạn. Liên kết tới `docs/data_dictionary.md` nếu có nhiều trường.

Data dictionary tối thiểu nên có:

| Field | Type | Meaning | Null policy | Example |
|---|---|---|---|---|
| `account_id` | string | Khóa account giả lập | Không null | A01 |
| `signup_at` | datetime UTC | Thời điểm bắt đầu cohort | Không null | 2026-01-01 |
| `acquisition_channel` | category | Kênh acquisition | Unknown nếu thiếu | Organic |
| `event_id` | string | Khóa event | Unique | EV01 |
| `event_name` | category | Tên event | Allowlist | core_value_completed |
| `event_at` | datetime UTC | Thời điểm event | Không null | 2026-01-03 |

### 6.5. Methodology và metric definitions

Tóm tắt các bước biến đổi và công thức. Đừng chỉ ghi “dùng pandas để phân tích”. Người đọc cần biết:

- Grain trước và sau khi join.
- Quy tắc deduplication.
- Cách xác định first event.
- Cửa sổ thời gian và timezone.
- Denominator và điều kiện maturity.
- Cách xử lý null, invalid timestamp, test account.
- Phương pháp thống kê nếu có.

### 6.6. Repository structure

Chèn cây thư mục ở mục 5, hoặc phiên bản thực tế của repository. Đảm bảo tên path và file đúng với nội dung đang có; không ghi thư mục dự kiến như thể đã tồn tại.

### 6.7. Prerequisites và installation

Ghi rõ:

- Phiên bản Python/R hoặc runtime.
- Package và version.
- Database/client/driver cần có.
- Quyền truy cập hoặc environment variables cần thiết.
- Cách cài đặt từ repository root.

Không tuyên bố “tested on Windows and Linux” nếu chỉ chạy trên một hệ điều hành.

### 6.8. How to run

Viết lệnh theo đúng thứ tự và đúng working directory. Nêu file đầu vào, tham số, nơi lưu output và cách chạy lại từ đầu. Nếu có SQL, nói rõ database dialect, schema giả định và cách cung cấp connection string an toàn.

### 6.9. Expected outputs và key findings

Nêu chính xác:

- Tên file output.
- Grain/shape hoặc cột chính.
- Kết quả kỳ vọng từ sample dataset.
- Hình/biểu đồ sẽ được tạo.
- Cách kiểm tra output có đúng không.

“Expected output” là kết quả tái lập từ input và code đã chỉ định, không phải kết quả hứa hẹn trên mọi dataset khác.

### 6.10. Limitations, next steps và contact

Nêu cỡ mẫu, coverage, missingness, tracking changes, selection bias, causal limits và phần chưa làm. Ghi cách báo lỗi hoặc người liên hệ theo phạm vi có thể công khai. Không công khai email cá nhân nếu không cần thiết.

## 7. Hướng dẫn môi trường và cách chạy

### 7.1. Prerequisites cho ví dụ

- Python 3.11.
- `pandas` để xử lý bảng và timestamp.
- PostgreSQL 15+ nếu muốn chạy phiên bản SQL minh họa; SQL query có thể được chuyển sang dialect khác.
- Git để clone repository.
- Terminal/PowerShell và quyền đọc các file trong repository.

Ví dụ `requirements.txt`:

~~~text
pandas==2.2.3
~~~

Version trên là version pin minh họa. Khi phát hành portfolio, pin version thực sự đã dùng và cân nhắc lockfile/`pip freeze` hoặc công cụ quản lý dependency phù hợp. Không copy version ví dụ nếu code của bạn chưa được kiểm tra với version đó.

### 7.2. Tạo virtual environment trên Windows PowerShell

Chạy từ repository root:

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
~~~

Nếu PowerShell chặn activation theo policy, người dùng có thể chạy interpreter trực tiếp bằng `.venv\Scripts\python.exe` hoặc làm theo policy do tổ chức quản lý. README không nên yêu cầu tắt bảo vệ hệ thống một cách rộng rãi.

### 7.3. Tạo virtual environment trên macOS/Linux

~~~bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
~~~

### 7.4. Xác nhận môi trường

~~~bash
python --version
python -m pip show pandas
~~~

Ghi nhận version thực tế trong README hoặc run manifest. Nếu dự án cần database, hãy hướng dẫn cách kiểm tra kết nối mà không in credential vào terminal log hoặc notebook output.

### 7.5. Chạy phân tích

Giả sử script nhận đường dẫn input, snapshot và output directory:

~~~bash
python src/analyze_activation.py \
  --accounts data/sample/accounts.csv \
  --events data/sample/events.csv \
  --snapshot-at "2026-02-01T23:59:59Z" \
  --output-dir outputs
~~~

Trên PowerShell, có thể viết một dòng:

~~~powershell
python src/analyze_activation.py --accounts data/sample/accounts.csv --events data/sample/events.csv --snapshot-at "2026-02-01T23:59:59Z" --output-dir outputs
~~~

Nếu code hiện tại không nhận command-line arguments, README phải ghi đúng cách chạy thực tế thay vì đưa ra lệnh minh họa không tương thích.

### 7.6. Cấu hình và secret

Đối với dự án kết nối warehouse, có thể dùng các biến như `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`. Chỉ ghi tên biến trong `.env.example`; file `.env` chứa giá trị thật phải nằm trong `.gitignore`.

README cần nói:

- Người dùng phải có quyền gì?
- Lấy credential từ hệ thống nào theo quy trình được duyệt?
- Script đọc biến môi trường nào?
- Cách xử lý lỗi thiếu credential?

Không chèn token, mật khẩu, private URL, customer identifier hoặc sample record nhạy cảm vào README. Nếu credential từng bị commit, xóa file khỏi repository là chưa đủ; cần revoke/rotate secret.

### 7.7. Chạy SQL

Nếu dự án có query SQL, ghi database dialect và điều kiện schema. Ví dụ:

~~~sql
WITH cohort AS (
    SELECT
        account_id,
        signup_at,
        acquisition_channel
    FROM accounts
    WHERE signup_at >= TIMESTAMP '2026-01-01 00:00:00'
      AND signup_at <  TIMESTAMP '2026-02-01 00:00:00'
      AND signup_at + INTERVAL '14 days'
          <= TIMESTAMP '2026-02-01 23:59:59'
),
first_value AS (
    SELECT
        c.account_id,
        c.signup_at,
        c.acquisition_channel,
        MIN(e.event_at) AS first_value_at
    FROM cohort c
    LEFT JOIN events e
      ON e.account_id = c.account_id
     AND e.event_name = 'core_value_completed'
     AND e.event_at >= c.signup_at
     AND e.event_at <= TIMESTAMP '2026-02-01 23:59:59'
    GROUP BY
        c.account_id,
        c.signup_at,
        c.acquisition_channel
)
SELECT
    acquisition_channel,
    COUNT(*) AS eligible_accounts,
    COUNT(*) FILTER (
        WHERE first_value_at < signup_at + INTERVAL '14 days'
    ) AS activated_within_14d,
    ROUND(
        COUNT(*) FILTER (
            WHERE first_value_at < signup_at + INTERVAL '14 days'
        )::numeric / NULLIF(COUNT(*), 0),
        4
    ) AS activation_rate_14d
FROM first_value
GROUP BY acquisition_channel
ORDER BY acquisition_channel;
~~~

Query này dùng cú pháp PostgreSQL. README phải nêu tên bảng/schema giả định, timezone của timestamp và quyền truy cập cần thiết. Nếu chạy trên BigQuery, Snowflake hoặc SQLite, cần chuyển cú pháp tương ứng và xác nhận kết quả không đổi.

## 8. Python: tạo kết quả có thể chạy lại

### 8.1. Script phân tích mẫu

Đoạn script sau minh họa cách nhận input và tham số từ command line, kiểm tra khóa/timestamp, lọc cohort đủ maturity, tìm first-value event, tính KPI và ghi output. Script giả định hai file CSV trong mục 3 nằm đúng path.

~~~python
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path

import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Summarize 14-day SaaS activation."
    )
    parser.add_argument("--accounts", required=True)
    parser.add_argument("--events", required=True)
    parser.add_argument("--snapshot-at", required=True)
    parser.add_argument("--output-dir", default="outputs")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    snapshot_at = pd.Timestamp(args.snapshot_at)
    if snapshot_at.tzinfo is None:
        raise ValueError("--snapshot-at must include a timezone, e.g. Z")
    snapshot_at = snapshot_at.tz_convert("UTC")

    cohort_start = pd.Timestamp("2026-01-01", tz="UTC")
    cohort_end = pd.Timestamp("2026-02-01", tz="UTC")

    accounts = pd.read_csv(args.accounts)
    events = pd.read_csv(args.events)

    required_accounts = {
        "account_id", "signup_at", "acquisition_channel"
    }
    required_events = {
        "event_id", "account_id", "event_name", "event_at"
    }
    if not required_accounts.issubset(accounts.columns):
        raise ValueError("accounts.csv is missing required columns")
    if not required_events.issubset(events.columns):
        raise ValueError("events.csv is missing required columns")

    if accounts["account_id"].isna().any():
        raise ValueError("account_id cannot be null")
    if accounts["account_id"].duplicated().any():
        raise ValueError("accounts must contain one row per account")
    if events["event_id"].isna().any():
        raise ValueError("event_id cannot be null")
    if events["event_id"].duplicated().any():
        raise ValueError("event_id must be unique")

    accounts["signup_at"] = pd.to_datetime(
        accounts["signup_at"], utc=True, errors="raise"
    )
    events["event_at"] = pd.to_datetime(
        events["event_at"], utc=True, errors="raise"
    )

    if accounts["signup_at"].isna().any():
        raise ValueError("signup_at cannot be null")
    if events["account_id"].isna().any():
        raise ValueError("event account_id cannot be null")
    if events["event_name"].isna().any():
        raise ValueError("event_name cannot be null")
    if events["event_at"].isna().any():
        raise ValueError("event_at cannot be null")

    unknown_accounts = (
        set(events["account_id"].dropna())
        - set(accounts["account_id"])
    )
    if unknown_accounts:
        raise ValueError(
            f"Events contain unknown accounts: {sorted(unknown_accounts)}"
        )

    cohort = accounts.loc[
        accounts["signup_at"].ge(cohort_start)
        & accounts["signup_at"].lt(cohort_end)
    ].copy()
    mature = cohort.loc[
        cohort["signup_at"] + pd.Timedelta(days=14) <= snapshot_at
    ].copy()
    if mature.empty:
        raise ValueError("No accounts have a complete 14-day follow-up")

    core_events = events.loc[
        events["event_name"].eq("core_value_completed")
        & events["event_at"].le(snapshot_at)
    ].sort_values("event_at")
    first_value = (
        core_events.drop_duplicates("account_id", keep="first")
        [["account_id", "event_at"]]
        .rename(columns={"event_at": "first_value_at"})
    )

    analysis = mature.merge(
        first_value,
        on="account_id",
        how="left",
        validate="one_to_one",
    )
    invalid_order = (
        analysis["first_value_at"].notna()
        & analysis["first_value_at"].lt(analysis["signup_at"])
    )
    if invalid_order.any():
        raise ValueError("A core-value event occurs before signup")

    analysis["days_to_value"] = (
        analysis["first_value_at"] - analysis["signup_at"]
    ).dt.total_seconds() / 86400
    analysis["is_on_time"] = (
        analysis["first_value_at"].notna()
        & analysis["first_value_at"].lt(
            analysis["signup_at"] + pd.Timedelta(days=14)
        )
    )
    analysis["activation_status"] = "late"
    analysis.loc[
        analysis["first_value_at"].isna(), "activation_status"
    ] = "no_value"
    analysis.loc[
        analysis["is_on_time"], "activation_status"
    ] = "on_time"

    on_time = int(analysis["is_on_time"].sum())
    late = int(analysis["activation_status"].eq("late").sum())
    no_value = int(analysis["activation_status"].eq("no_value").sum())
    eligible = int(analysis["account_id"].nunique())
    median_ttv = analysis["days_to_value"].median()

    summary = pd.DataFrame([{
        "cohort_start": cohort_start.isoformat(),
        "cohort_end_exclusive": cohort_end.isoformat(),
        "snapshot_at": snapshot_at.isoformat(),
        "eligible_accounts": eligible,
        "activated_within_14d": on_time,
        "late_activations": late,
        "no_value": no_value,
        "activation_rate_14d": on_time / eligible,
        "accounts_with_first_value": int(
            analysis["first_value_at"].notna().sum()
        ),
        "median_ttv_days": median_ttv,
    }])

    by_channel = (
        analysis.groupby("acquisition_channel", dropna=False)
        .agg(
            eligible_accounts=("account_id", "nunique"),
            activated_within_14d=("is_on_time", "sum"),
        )
        .reset_index()
    )
    by_channel["activation_rate_14d"] = (
        by_channel["activated_within_14d"]
        / by_channel["eligible_accounts"]
    )

    detail = analysis[[
        "account_id", "acquisition_channel", "signup_at",
        "first_value_at", "days_to_value", "activation_status"
    ]].copy()

    output_dir = Path(args.output_dir)
    tables_dir = output_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    summary.to_csv(tables_dir / "activation_summary.csv", index=False)
    by_channel.to_csv(
        tables_dir / "activation_by_channel.csv", index=False
    )
    detail.to_csv(
        tables_dir / "account_activation_detail.csv", index=False
    )

    manifest = {
        "snapshot_at": snapshot_at.isoformat(),
        "cohort_start": cohort_start.isoformat(),
        "cohort_end_exclusive": cohort_end.isoformat(),
        "python_version": platform.python_version(),
        "pandas_version": pd.__version__,
        "accounts_input": str(Path(args.accounts)),
        "events_input": str(Path(args.events)),
        "eligible_accounts": eligible,
    }
    (output_dir / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )

    print(summary.to_string(index=False))
    print(f"Outputs written to: {output_dir.resolve()}")


if __name__ == "__main__":
    main()
~~~

### 8.2. Vì sao script có các bước kiểm tra?

- Kiểm tra cột bắt buộc để phát hiện schema drift.
- Kiểm tra `account_id` duy nhất để giữ grain account.
- Kiểm tra `event_id` duy nhất để tránh event bị replay.
- Parse timestamp theo UTC để không so sánh thời gian mơ hồ.
- Kiểm tra event có account hợp lệ và không xảy ra trước signup.
- Lọc cohort đủ 14 ngày trước khi tính denominator.
- Dùng `validate="one_to_one"` khi join first event với account summary.
- Lưu tham số và version vào manifest để truy nguyên lần chạy.

Script minh họa này chưa xử lý mọi tình huống production như event late-arriving, account merge, event correction hoặc nhiều định nghĩa core-value. README của dự án thật phải nói rõ các trường hợp đã xử lý và chưa xử lý.

### 8.3. Chạy script và kiểm tra output

Lệnh chạy từ repository root:

~~~bash
python src/analyze_activation.py --accounts data/sample/accounts.csv --events data/sample/events.csv --snapshot-at "2026-02-01T23:59:59Z" --output-dir outputs
~~~

Sau khi chạy, dự kiến có:

~~~text
outputs/
├── run_manifest.json
└── tables/
    ├── activation_summary.csv
    ├── activation_by_channel.csv
    └── account_activation_detail.csv
~~~

Không ghi các file trên vào README như thể chúng đã được sinh ra nếu chưa chạy script. Trong portfolio, có thể commit một bản output mẫu đã kiểm tra và ghi rõ đó là output của commit/dataset nào.

## 9. README mẫu hoàn chỉnh cho dự án minh họa

Khối dưới đây là một mẫu README có thể dùng làm điểm bắt đầu. Khi áp dụng cho repository của mình, hãy thay đường dẫn, phiên bản, source, lệnh và kết quả bằng thông tin đã kiểm tra thực tế. Không giữ lại claim “tested” nếu chưa chạy.

~~~~markdown
# SaaS Activation Analysis

Phân tích tỷ lệ account hoàn thành workflow cốt lõi trong 14 ngày đầu
và mô tả time-to-first-value theo acquisition channel.

## Executive summary

Dự án sử dụng dataset tổng hợp gồm 8 account đăng ký trong tháng 01/2026.
Activation trong 14 ngày là 5/8 (62,5%). Median time-to-first-value
của 6 account có event là 3,5 ngày. Mẫu nhỏ chỉ minh họa pipeline và
không dùng để xếp hạng channel hoặc suy luận quan hệ nhân quả.

## Business questions

- RQ1: Tỷ lệ account đạt core-value event trong 14 ngày là bao nhiêu?
- RQ2: Median time-to-first-value của account có event là bao nhiêu?
- RQ3: Activation rate mô tả theo acquisition channel thế nào?

## Data sources

| File | Grain | Mô tả |
|---|---|---|
| data/sample/accounts.csv | Một account | Signup timestamp và channel |
| data/sample/events.csv | Một event | Core-value event giả lập |

Dataset được tạo tổng hợp cho mục đích học tập; không chứa dữ liệu
khách hàng thật. Event source được giả định đầy đủ tới snapshot
2026-02-01T23:59:59Z.

## Metrics

- Activation 14d: distinct account có core-value event trong khoảng
  [signup_at, signup_at + 14 days), chia cho account đủ 14 ngày follow-up.
- TTV: first core-value event trừ signup timestamp.
- Channel rate: on-time accounts chia cho eligible accounts trong channel.

## Requirements

- Python 3.11
- pandas 2.2.3

## Setup

~~~bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
~~~

Trên Windows PowerShell, activate bằng:
~~~powershell
.\.venv\Scripts\Activate.ps1
~~~

## Run

~~~bash
python src/analyze_activation.py \
  --accounts data/sample/accounts.csv \
  --events data/sample/events.csv \
  --snapshot-at "2026-02-01T23:59:59Z" \
  --output-dir outputs
~~~

## Expected outputs

- outputs/tables/activation_summary.csv
- outputs/tables/activation_by_channel.csv
- outputs/tables/account_activation_detail.csv
- outputs/run_manifest.json

Với sample dataset đi kèm, kỳ vọng:

| Metric | Expected |
|---|---:|
| Eligible accounts | 8 |
| Activated within 14d | 5 |
| Late activation | 1 |
| No value | 2 |
| Activation rate | 62,5% |
| Accounts with first value | 6 |
| Median TTV | 3,5 days |

## Limitations

- Dataset tổng hợp, không đại diện hành vi khách hàng thật.
- Channel groups rất nhỏ; không dùng để xếp hạng acquisition channel.
- Không đánh giá retention, revenue hoặc causal impact.
- Kết quả phụ thuộc vào định nghĩa core_value_completed và event completeness.

## Reproducibility

Script ghi snapshot, cohort window, Python version và pandas version
vào outputs/run_manifest.json. Thay đổi metric definition cần cập nhật
version và ghi lại trong changelog.

## License

Xem LICENSE để biết quyền sử dụng code. Quyền sử dụng dataset (nếu
thay bằng nguồn khác) phải được kiểm tra riêng theo license của publisher.
~~~~

### 9.1. Vì sao mẫu README này dễ kiểm tra?

- Câu hỏi và metric nằm trước phần lệnh chạy.
- Nguồn dữ liệu có tên file và grain.
- Snapshot và activation window được ghi rõ.
- Lệnh chạy có đủ input, tham số thời gian và output directory.
- Kết quả mong đợi có numerator/denominator và đơn vị.
- Limitations nói rõ dữ liệu tổng hợp và sample nhỏ.
- License của code và dataset không bị gộp làm một.

### 9.2. Link tương đối trong README

Ưu tiên link tới file trong repository:

- `[Metric contract](docs/metric_contract.md)`
- `[Data dictionary](docs/data_dictionary.md)`
- `[SQL query](sql/activation_summary.sql)`
- `[Analysis script](src/analyze_activation.py)`

Link phải đúng path và đúng chữ hoa/thường theo hệ thống lưu trữ. Trước khi publish, mở từng link trong giao diện repository để xác nhận không bị 404.

## 10. Kết quả mong đợi và cách đối chiếu

### 10.1. Summary output

Với sample dataset trong bài, bảng summary có thể được trình bày như sau:

| Field | Giá trị kỳ vọng | Ý nghĩa |
|---|---:|---|
| eligible_accounts | 8 | Account đủ 14 ngày follow-up |
| activated_within_14d | 5 | Account có core value trong window |
| late_activations | 1 | Có value sau day 14 |
| no_value | 2 | Không có value tới snapshot |
| activation_rate_14d | 0.625 | 5 chia 8 |
| accounts_with_first_value | 6 | Có event hợp lệ trước snapshot |
| median_ttv_days | 3.5 | Median của sáu TTV |

Nếu CSV lưu tỷ lệ dạng decimal, `0.625` tương đương `62.5%`. README phải nói rõ cách lưu và cách format; không để người đọc nhầm 0.625% với 62.5%.

### 10.2. Channel output

| acquisition_channel | eligible_accounts | activated_within_14d | activation_rate_14d |
|---|---:|---:|---:|
| Organic | 3 | 2 | 0.6667 |
| Paid | 2 | 1 | 0.5000 |
| Referral | 2 | 2 | 1.0000 |
| Partner | 1 | 0 | 0.0000 |

Đây là kết quả mô tả. Với denominator 1 hoặc 2, tỷ lệ thay đổi rất mạnh khi một account đổi trạng thái. Không kết luận Referral tốt nhất hoặc Partner kém nhất từ mẫu này.

### 10.3. Account detail output

| Account | First value | TTV | Status |
|---|---|---:|---|
| A01 | 03/01/2026 | 2 | on_time |
| A02 | 12/01/2026 | 10 | on_time |
| A03 | — | — | no_value |
| A04 | 07/01/2026 | 3 | on_time |
| A05 | 20/01/2026 | 15 | late |
| A06 | 10/01/2026 | 4 | on_time |
| A07 | — | — | no_value |
| A08 | 09/01/2026 | 1 | on_time |

### 10.4. Kiểm tra kết quả tái lập

Sau khi chạy, đối chiếu:

1. Có đúng 8 account mature không?
2. Tổng on-time + late + no-value có bằng 8 không?
3. Có đúng 6 account có first-value event không?
4. Median TTV có bằng 3,5 ngày không?
5. Tổng eligible theo channel có bằng 8 không?
6. Tỷ lệ mỗi channel có đúng numerator/denominator không?
7. Detail table có đúng một dòng/account không?

Nếu kết quả khác, đừng sửa README để khớp output một cách máy móc. Kiểm tra snapshot, timezone, điều kiện biên 14 ngày, duplicate event, cohort filter và phiên bản dataset trước.

## 11. Reproducibility và kiểm thử

### 11.1. Reproducibility manifest

Một lần chạy nên lưu ít nhất:

- Git commit hoặc release tag của code.
- Input file name và version/hash nếu được phép.
- Cohort window và snapshot timestamp.
- Metric definition version.
- Python/R version và dependency versions.
- Database dialect/schema version nếu dùng SQL.
- Thời điểm chạy, output paths và run ID.

Manifest trong ví dụ đã ghi snapshot, cohort window, Python và pandas version. Dự án thật nên bổ sung code commit và input checksum để phát hiện input bị thay đổi mà tên file không đổi.

### 11.2. Cố định tham số thay vì sửa code thủ công

Các giá trị như snapshot, cohort start/end, activation window và output path nên là command-line arguments hoặc config có version. README cần ghi default và ví dụ override. Không để người đọc phải sửa trực tiếp hằng số giữa script mới chạy được.

Nếu dùng config file, có thể trình bày:

~~~yaml
cohort:
  start: "2026-01-01T00:00:00Z"
  end_exclusive: "2026-02-01T00:00:00Z"
snapshot_at: "2026-02-01T23:59:59Z"
activation_window_days: 14
core_value_event: "core_value_completed"
timezone: "UTC"
~~~

Đây là ví dụ config; phải bảo đảm script thực sự đọc file config trước khi ghi hướng dẫn chạy bằng config.

### 11.3. Kiểm thử metric

Một test nhỏ giúp phát hiện thay đổi ngoài ý muốn:

~~~python
import unittest
from pathlib import Path

import pandas as pd


class ActivationOutputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path("outputs/tables")
        cls.summary = pd.read_csv(base / "activation_summary.csv")
        cls.channels = pd.read_csv(
            base / "activation_by_channel.csv"
        )
        cls.detail = pd.read_csv(
            base / "account_activation_detail.csv"
        )

    def test_summary_counts(self):
        row = self.summary.iloc[0]
        self.assertEqual(row["eligible_accounts"], 8)
        self.assertEqual(row["activated_within_14d"], 5)
        self.assertEqual(row["late_activations"], 1)
        self.assertEqual(row["no_value"], 2)

    def test_activation_rate_and_ttv(self):
        row = self.summary.iloc[0]
        self.assertAlmostEqual(row["activation_rate_14d"], 0.625)
        self.assertAlmostEqual(row["median_ttv_days"], 3.5)

    def test_channel_denominators_sum_to_cohort(self):
        self.assertEqual(
            self.channels["eligible_accounts"].sum(), 8
        )
        self.assertEqual(
            self.channels["activated_within_14d"].sum(), 5
        )

    def test_one_detail_row_per_account(self):
        self.assertEqual(len(self.detail), 8)
        self.assertEqual(self.detail["account_id"].nunique(), 8)


if __name__ == "__main__":
    unittest.main()
~~~

Chạy test từ repository root:

~~~bash
python -m unittest discover -s tests -v
~~~

Test trên giả định pipeline đã chạy và sinh outputs. Nếu test được thiết kế để gọi trực tiếp hàm tính metric, tách logic khỏi hàm điều phối chương trình để test không cần đọc file output. README phải nói test chạy trước hay sau pipeline.

### 11.4. Deterministic và nondeterministic steps

Với phép tổng hợp CSV như ví dụ, cùng input, code và parameters phải cho cùng kết quả. Với sampling, machine learning, simulation hoặc thuật toán ngẫu nhiên:

- Ghi random seed.
- Ghi version thư viện.
- Ghi tham số và cách chia train/test.
- Phân biệt kết quả deterministic với kết quả có sai khác nhỏ do môi trường.
- Không tuyên bố tái lập bit-for-bit nếu thư viện/hardware không bảo đảm điều đó.

### 11.5. Git hygiene

Ví dụ `.gitignore`:

~~~gitignore
.venv/
__pycache__/
*.py[cod]
.env
data/raw/
outputs/tmp/
.ipynb_checkpoints/
~~~

Không ignore toàn bộ `outputs/` nếu README cần artifact mẫu để người xem đánh giá. Chọn output có ích, ghi nguồn gốc và không commit file tạm hoặc dữ liệu không được phép chia sẻ.

Trước khi publish, xem lại:

~~~bash
git status --short
git diff --check
git diff --stat
~~~

Kiểm tra cả file đã staged và untracked. Một secret mới tạo trong file untracked vẫn có thể bị commit nếu không xem trạng thái Git.

## 12. Cách trình bày kết quả mà không phóng đại

### 12.1. Phân biệt bốn lớp thông tin

| Lớp | Ví dụ | Cách viết |
|---|---|---|
| Data fact | Có 8 account trong cohort | Nêu source và snapshot |
| Descriptive result | 5/8 activated trong 14 ngày | Nêu numerator/denominator |
| Hypothesis | Channel mix có thể liên quan tới khác biệt activation | Gọi là giả thuyết cần kiểm tra |
| Causal conclusion | Channel A làm activation tăng | Chỉ nêu nếu thiết kế nhận dạng nhân quả hỗ trợ |

README portfolio không cần biến mọi phát hiện thành causal claim. Mô tả chính xác, có thể kiểm tra thường thuyết phục hơn một kết luận mạnh nhưng thiếu bằng chứng.

### 12.2. Viết findings theo cấu trúc

Một finding tốt có:

1. Kết quả và đơn vị.
2. Numerator/denominator.
3. Thời gian/cohort.
4. So sánh phù hợp (nếu có).
5. Giới hạn hoặc uncertainty.
6. Hàm ý kinh doanh có điều kiện.

Ví dụ: “Trong 8 account đã đủ 14 ngày follow-up, 5 account đạt core-value event trong window (62,5%). Một account đạt value muộn và hai account chưa có event tại snapshot. Đây là mẫu tổng hợp nhỏ, nên kết quả chỉ xác nhận logic minh họa chứ không ước lượng hiệu quả onboarding của doanh nghiệp.”

### 12.3. Hình ảnh và chart trong README

- Chỉ nhúng chart đã được sinh ra và kiểm tra.
- Đặt tên file mô tả nội dung, ví dụ `activation_by_channel.png`.
- Có caption giải thích cohort, denominator, time window và đơn vị.
- Dùng relative path như `outputs/figures/activation_by_channel.png`.
- Không dùng screenshot chứa PII hoặc thông tin nội bộ.
- Nếu hình lớn, cân nhắc thumbnail hoặc link tới bản độ phân giải cao.

Đừng nhúng chart không có trục, đơn vị hoặc nguồn dữ liệu. Một chart trong README phải tự hiểu được khi tách khỏi notebook.

### 12.4. Kết luận và recommendation

Kết luận nên trả lời RQ đã nêu ở đầu README. Recommendation cần gắn với evidence và nói rõ điều kiện xác minh tiếp theo.

Với ví dụ này, có thể đề xuất kiểm tra event instrumentation và thu thập thêm cohort trước khi so sánh channel. Không thể khuyến nghị tăng ngân sách Referral chỉ vì tỷ lệ 2/2 đạt 100%.

## 13. Những lỗi README thường gặp

| Lỗi | Vì sao gây khó cho người đọc | Cách sửa |
|---|---|---|
| Chỉ có tiêu đề và ảnh | Không biết câu hỏi và kết quả | Thêm summary, question và findings |
| Mục tiêu “explore data” | Không có phạm vi để đánh giá | Viết RQ cụ thể và decision |
| Không ghi nguồn | Không thể xác minh provenance/license | Source register và access date |
| Không nêu grain | Dễ hiểu sai count và join | Ghi một dòng đại diện cho gì |
| Không định nghĩa metric | Cùng tên nhưng cách tính khác | Metric contract và version |
| Denominator không rõ | Tỷ lệ không thể diễn giải | Ghi numerator/denominator |
| Bỏ qua cohort maturity | Account mới bị tính sai | Nêu eligibility/follow-up window |
| Lệnh chạy thiếu bước | Người đọc không tái lập được | Prerequisites, setup, run order |
| Version phụ thuộc không pin | Môi trường khác cho kết quả khác | Ghi runtime/dependency versions |
| Lệnh không khớp code | README gây lỗi ngay lần đầu | Chạy thử command trên clean environment |
| Đường dẫn output sai | Người đọc không tìm thấy artifact | Kiểm tra relative links và output paths |
| Ghi kết quả chưa chạy | Mất độ tin cậy | Đánh dấu expected hoặc chưa xác minh |
| Không có limitations | Người đọc suy rộng kết quả | Nêu sample, bias và coverage |
| Gộp code license và data license | Có thể chia sẻ dữ liệu trái phép | Ghi riêng quyền của từng nguồn |
| Commit .env/secret | Lộ credential | .gitignore, rotate secret, secret scanning |
| Đưa dữ liệu nội bộ lên public repo | Rủi ro privacy/confidentiality | Dùng synthetic/approved sample |
| README quá dài và lặp | Khó tìm hướng dẫn quan trọng | Tóm tắt và liên kết docs chi tiết |
| Chứa placeholder chưa thay | Dự án có vẻ chưa hoàn thiện | Tìm TODO/TBD/placeholder trước publish |
| Không ghi version hoặc snapshot | Không tái lập được kết quả cụ thể | Manifest, tag và source watermark |
| Dùng causal wording quá mức | Kết luận vượt thiết kế | Phân biệt observation và causality |

## 14. Bài tập thực hành

Hãy dùng dự án SaaS activation trong mục 3–10. Trả lời bằng README hoặc ghi chú thiết kế trước khi xem đáp án.

### Bài 1 — Người đọc

Nêu ba nhóm người đọc README của một portfolio Data Analyst và thông tin quan trọng nhất mỗi nhóm cần tìm.

### Bài 2 — Problem statement

Viết lại câu “Tôi muốn phân tích dữ liệu người dùng” thành một câu hỏi có đối tượng, outcome, time window và quyết định cần hỗ trợ.

### Bài 3 — Scope

Với dự án activation 14 ngày, nêu hai câu hỏi nằm trong phạm vi và hai câu hỏi nằm ngoài phạm vi.

### Bài 4 — Provenance

Liệt kê ít nhất sáu thuộc tính cần ghi cho một dataset lấy từ nguồn công khai.

### Bài 5 — Metric definition

Với cohort 8 account, 5 on-time, 1 late và 2 no-value, tính activation 14d. Account late có nằm trong numerator không?

### Bài 6 — TTV

Sáu TTV là 2, 10, 3, 15, 4 và 1 ngày. Tính median và nêu thông tin cần đi kèm.

### Bài 7 — Channel breakdown

Tính activation rate cho Organic (2/3), Paid (1/2), Referral (2/2) và Partner (0/1). Có được kết luận Referral hiệu quả nhất không?

### Bài 8 — Maturity

Account signup ngày 28/01, snapshot 01/02. Account có được đưa vào denominator activation 14d không? Nêu điều kiện thời gian.

### Bài 9 — Repository

Thiết kế cây thư mục cho một dự án dùng CSV, SQL, Python, tests và outputs. Chỉ ra file nào không nên commit.

### Bài 10 — Run instructions

Viết các bước tạo virtual environment, cài dependency và chạy script trên Windows PowerShell.

### Bài 11 — Expected outputs

Liệt kê bốn artifact script mẫu tạo ra và hai cách kiểm tra chúng khớp với sample dataset.

### Bài 12 — Claims và limitations

Viết một finding đúng mức bằng chứng cho kết quả Referral 2/2 và nêu một câu kết luận không được phép viết.

### Bài 13 — Secret và license

Một dự án dùng dữ liệu nội bộ, có .env và một file CSV chứa email khách hàng. Nêu cách xử lý trước khi công khai portfolio.

### Bài 14 — Reproducibility

Liệt kê sáu thông tin nên ghi trong run manifest để một người khác tái lập kết quả.

### Bài 15 — README review

README ghi “Run python analysis.py” nhưng script cần hai CSV, snapshot date và output directory. Sửa hướng dẫn để người đọc không phải đoán.

## 15. Đáp án và tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự làm</summary>

**Bài 1 — Người đọc.**

- Nhà tuyển dụng: câu hỏi, đóng góp, kỹ năng và kết quả chính.
- Analyst/reviewer: source, metric, code structure và lệnh chạy.
- Business stakeholder: finding, implication, limitation và decision.

**Bài 2 — Problem statement.**

Ví dụ: “Trong cohort account đăng ký tháng 01/2026, tỷ lệ account hoàn thành core-value event trong 14 ngày là bao nhiêu và nhóm CS cần ưu tiên account nào để cải thiện onboarding?” Câu hỏi xác định đối tượng, outcome, window và quyết định.

**Bài 3 — Scope.**

Trong phạm vi: activation rate 14d; median TTV; mô tả theo channel. Ngoài phạm vi: dự báo churn; chứng minh channel gây ra activation; đo causal impact của chiến dịch.

**Bài 4 — Provenance.**

Tên/publisher, URL, access date, license/terms, time coverage, geography/product scope, grain, keys, schema, privacy status, transformation và limitations. Chỉ cần sáu thuộc tính để đạt mức tối thiểu; dự án tốt nên ghi đầy đủ.

**Bài 5 — Activation.**

\[
Activation_{14d}=5/8=62.5\%.
\]

Account late không nằm trong numerator 14d; vẫn được báo riêng ở trạng thái late.

**Bài 6 — TTV.**

Sắp xếp 1, 2, 3, 4, 10, 15. Median = \((3+4)/2=3.5\) ngày. Báo cùng số account có first value (6/8) và no-value count (2).

**Bài 7 — Channel.**

- Organic: 2/3 = 66,7%.
- Paid: 1/2 = 50%.
- Referral: 2/2 = 100%.
- Partner: 0/1 = 0%.

Không kết luận Referral tốt nhất vì denominator rất nhỏ và không có thiết kế nhân quả.

**Bài 8 — Maturity.**

Không. Từ 28/01 đến snapshot 01/02 chưa đủ 14 ngày follow-up. Chỉ account thỏa `signup_at + 14 days <= snapshot_at` mới đủ điều kiện.

**Bài 9 — Repository.**

Ví dụ gồm README, data/sample, data/raw, sql, src, tests, outputs, docs, requirements và config. Không commit .env, credential, dữ liệu cá nhân, raw data nội bộ hoặc file không có quyền chia sẻ.

**Bài 10 — Run instructions.**

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python src/analyze_activation.py --accounts data/sample/accounts.csv --events data/sample/events.csv --snapshot-at "2026-02-01T23:59:59Z" --output-dir outputs
~~~

Phải chạy từ repository root và bảo đảm file input có mặt.

**Bài 11 — Expected outputs.**

`activation_summary.csv`, `activation_by_channel.csv`, `account_activation_detail.csv` và `run_manifest.json`. Kiểm tra tổng eligible bằng 8, on-time bằng 5, late bằng 1, no-value bằng 2; hoặc kiểm tra channel denominator cộng thành 8 và detail có 8 account duy nhất.

**Bài 12 — Claims và limitations.**

Finding phù hợp: “Trong sample tổng hợp, 2/2 account Referral đạt activation trong 14 ngày; denominator quá nhỏ để so sánh channel.” Không được viết “Referral làm activation tăng” hoặc “Referral là kênh hiệu quả nhất”.

**Bài 13 — Secret và license.**

Không public .env hoặc CSV email. Xác minh quyền sử dụng dữ liệu nội bộ; xin phê duyệt trước khi công bố; thay bằng synthetic/approved aggregate data; xóa secret khỏi Git và rotate nếu đã lộ; ghi riêng license code và data source. Chỉ xóa tên/email không bảo đảm dữ liệu đã anonymize.

**Bài 14 — Reproducibility.**

Ví dụ: code commit, input version/hash, snapshot, cohort window, metric definition version, Python/pandas versions, database schema/dialect, run ID và output path. Chỉ cần sáu thông tin cơ bản nhưng cần đủ để tái lập trong bối cảnh dự án.

**Bài 15 — README review.**

Viết rõ prerequisite, setup, input paths, tham số snapshot và output path, ví dụ:

~~~bash
python src/analyze_activation.py --accounts data/sample/accounts.csv --events data/sample/events.csv --snapshot-at "2026-02-01T23:59:59Z" --output-dir outputs
~~~

Nêu working directory là repository root và liệt kê output files được tạo.

</details>

## 16. Checklist review README trước khi publish

### A. Câu hỏi và phạm vi

- [ ] Tiêu đề mô tả đúng chủ đề.
- [ ] Executive summary nói được bài toán, dữ liệu và kết quả chính.
- [ ] Có stakeholder, decision và research questions.
- [ ] Grain, cohort, time window và snapshot được ghi.
- [ ] Inclusion/exclusion và non-goals rõ ràng.

### B. Dữ liệu và phương pháp

- [ ] Nguồn có publisher/owner, link/access path và access date.
- [ ] License/terms và quyền chia sẻ được xác minh.
- [ ] Grain, keys, schema và data dictionary có thể tìm thấy.
- [ ] Privacy status và cách xử lý dữ liệu nhạy cảm được nêu.
- [ ] Transformation, deduplication, null và timezone được mô tả.
- [ ] Metric có numerator, denominator, window và maturity rule.
- [ ] Limitations và giả định không bị bỏ qua.

### C. Môi trường và cách chạy

- [ ] Runtime và dependency versions được ghi.
- [ ] Lệnh cài đặt chạy từ working directory đã nêu.
- [ ] Lệnh phân tích có đủ input và parameters.
- [ ] SQL nêu dialect, schema và quyền truy cập.
- [ ] Secret chỉ nằm trong environment/secret manager, không trong Git.
- [ ] Đường dẫn và link tương đối đã được mở kiểm tra.
- [ ] README không tuyên bố hệ điều hành đã test nếu chưa thử.

### D. Output và kết quả

- [ ] Output file names và grain/columns được nêu.
- [ ] Expected results có numerator/denominator và đơn vị.
- [ ] Sample output được phân biệt với output chưa chạy.
- [ ] Kết quả trong README khớp với code, input và metric version.
- [ ] Hình có caption, thời gian, nguồn và denominator.
- [ ] Findings không vượt quá bằng chứng.

### E. Portfolio quality

- [ ] Repository tree phản ánh file thực có.
- [ ] Có README ngắn gọn, không lặp notebook.
- [ ] Có metric/data docs khi cần.
- [ ] Có manifest hoặc cách truy nguyên run.
- [ ] Có test hoặc validation phù hợp.
- [ ] Không có TODO/TBD/placeholder chưa thay.
- [ ] Không có PII, credential hoặc raw data trái phép.
- [ ] Code license và data license được phân biệt.
- [ ] README được xem trên giao diện repository sau khi publish.
- [ ] **STEP 4 chỉ hoàn thành phần viết Knowledge; chưa thực hiện Content QA STEP 6.**

## Ghi nhớ

README là điểm bắt đầu để người khác hiểu và tái lập một dự án phân tích. Hãy trình bày theo thứ tự **câu hỏi → nguồn dữ liệu → metric/phương pháp → môi trường và lệnh chạy → output mong đợi → giới hạn**. Mỗi nguồn cần provenance, grain, quyền sử dụng và giới hạn; mỗi metric cần numerator, denominator, time window và maturity rule. Hướng dẫn chạy phải khớp với repository và code thực tế, có runtime/dependency version, input, parameters và output paths. Kết quả mong đợi phải đối chiếu được với sample data, không phải con số tự đặt để làm portfolio đẹp hơn. Trong ví dụ SaaS tổng hợp, activation 14 ngày là **5/8 = 62,5%**, median TTV của sáu account có event là **3,5 ngày**; channel sample quá nhỏ để xếp hạng hoặc kết luận nhân quả. Một README tốt giúp người đọc kiểm tra chính xác điều gì đã làm, điều gì chưa làm và cách tái lập kết quả trong điều kiện đã nêu — đó là bằng chứng về năng lực phân tích và tính chuyên nghiệp của Data Analyst.
