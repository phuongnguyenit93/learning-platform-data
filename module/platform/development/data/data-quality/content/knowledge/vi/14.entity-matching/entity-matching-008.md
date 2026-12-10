# Đặt ngưỡng tự động ghép, tự động tách và cần xét duyệt

Một hệ thống quản lý khách hàng nhận hai hồ sơ từ CRM và ứng dụng di động. Mô hình đối sánh cho cặp này điểm `0,998`: có nên **tự động ghép** chúng thành cùng một thực thể? Với cặp khác có điểm `0,015`, có thể **tự động xác định không cùng thực thể** không? Và nếu một cặp **đã nằm trong cùng nhóm khách hàng** đột nhiên chỉ còn điểm `0,015` sau khi cập nhật dữ liệu, có nên **tự động tách nhóm đang hoạt động**?

Ba câu hỏi trông giống nhau nhưng có **mức độ rủi ro và hậu quả dữ liệu khác nhau**. Ghép nhầm có thể trộn giao dịch, thông tin cá nhân hoặc quyền truy cập. Bỏ sót liên kết có thể làm đếm thừa khách hàng. Tách một nhóm đã được sử dụng bởi các hệ thống khác có thể phá vỡ khóa tham chiếu, lịch sử và báo cáo đã công bố. Vì vậy, **ngưỡng điểm đối sánh chỉ là một phần của chính sách quyết định**, không phải lệnh tự động thay đổi dữ liệu.

Bài thuộc chương **Đối sánh thực thể** của mô-đun **DATA_QUALITY**. Trong mô-đun, người học đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, đồng thời thực hành data profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát chất lượng bằng SQL/Java. Bài tập trung vào cách xây dựng **vùng tự ghép, tự không-ghép và cần xét duyệt**, hiệu chỉnh ngưỡng dựa trên bằng chứng, đồng thời bảo vệ quy trình merge/split có khả năng kiểm toán.

> **Thông điệp:** Một điểm `match_score` cao **chưa đủ để được phép merge**, một điểm thấp **không đủ để tự động chia tách một cluster đang tồn tại**, và “không có ứng viên” **không đồng nghĩa chắc chắn hai thực thể khác nhau**. Cần dùng ngưỡng kết hợp điều kiện cứng, chất lượng bằng chứng, mục đích sử dụng và lịch sử quyết định.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **auto-link/auto-merge**, **auto-no-link (không ghép một cặp)**, **review** và **split/unmerge một liên kết đã có**.
2. Thiết kế quy tắc **hai ngưỡng và ba vùng** để xử lý cặp ứng viên, kèm cổng kiểm tra bằng chứng và các ràng buộc không được vi phạm.
3. Giải thích sự khác biệt giữa **điểm tương tự**, **xác suất đã hiệu chuẩn**, **quy tắc chắc chắn** và **phán quyết có thẩm quyền**.
4. Lựa chọn ngưỡng dựa trên **false merge, missed link, chi phí sai, năng lực xét duyệt, precision/recall** và mức rủi ro của consumer.
5. Phân biệt các bước **candidate generation (blocking)**, **pair classification**, **cluster construction** và **survivorship**; không nhầm metric ở bước này với bước khác.
6. Viết SQL PostgreSQL phân loại cặp theo policy version, đo số lượng quyết định và đối chiếu kết quả với nhãn kiểm chứng.
7. Dùng Java 17+ để triển khai logic phân vùng quyết định nhất quán với SQL và không cho điểm số vượt qua quy tắc an toàn.
8. Thiết kế quy trình **xét duyệt, đảo quyết định, audit, shadow run, replay** và giám sát tác động tới dữ liệu downstream.

## 2. Làm rõ ý nghĩa của “ghép”, “tách” và “xét duyệt”

### 2.1. Phân loại ở mức cặp chưa liên kết

Giả sử đã xác định hai hồ sơ `A` và `B` là **cặp ứng viên** trong phạm vi được phép so sánh.

| Quyết định | Ý nghĩa | Có đổi global entity ID ngay không? |
|---|---|---|
| **AUTO_LINK_CANDIDATE** | Điểm và bằng chứng đủ mạnh để đề xuất liên kết tự động | **Chưa**. Còn phải qua kiểm tra an toàn ở mức cluster và giao dịch công bố. |
| **AUTO_NO_LINK** | Bằng chứng đủ mạnh để không liên kết cặp này trong **phiên bản đánh giá hiện tại** | Không tạo link; **không xóa** các liên kết khác. |
| **REVIEW** | Chưa thể quyết định an toàn từ dữ liệu hiện có | Đưa vào hàng đợi xét duyệt, giữ hai nguồn và bằng chứng. |
| **UNKNOWN/NOT_EVALUATED** | Chưa có dữ liệu, chưa tạo cặp hoặc kiểm tra thất bại | Không tự gắn nhãn `NON_MATCH`. |

Trong nhiều tài liệu, `AUTO_NO_LINK` được gọi là **auto-reject**, **auto-nonmatch** hoặc đôi khi là **“tự động tách” ở bước đối sánh cặp**. Cách gọi này **không đồng nghĩa** với tách một cụm thực thể đã từng ghép.

### 2.2. Tách một liên kết hiện hữu là nghiệp vụ khác

Nếu hồ sơ A và B **đã cùng `global_entity_id`**, việc kết luận “không nên ghép thêm” không đủ để thay đổi dữ liệu. Hệ thống có thể phải:

- Xem các cạnh liên kết khác trong cluster: A–C và C–B có còn hợp lệ không?
- Kiểm tra ràng buộc **cannot-link** hoặc ID đã xác minh mâu thuẫn.
- Xác định người, doanh thu, tài khoản, quyền và fact downstream chịu tác động.
- Tạo quyết định **SPLIT_REVIEW** hoặc quy trình split được phê duyệt riêng.
- Tính lại map nguồn→entity, các khóa alias, lịch sử hiệu lực và dữ liệu đã công bố.

**Quy tắc cơ bản của bài:** `score thấp` tự động **không tạo liên kết mới** đối với cặp chưa link, nhưng `score thấp` của cặp **đã cùng cluster** chỉ tạo **tín hiệu xét duyệt tách**. Tự động unmerge chỉ phù hợp khi có **bằng chứng xác quyết, policy riêng đã duyệt và cơ chế phục hồi đầy đủ**; đây không phải mặc định của mô hình hai ngưỡng.

## 3. Tiền đề quan trọng: điểm số có nghĩa gì?

Một mô hình có thể trả:

- **Similarity score:** mức giống nhau theo công thức/embedding, ví dụ `0,98`. Chưa chắc đó là xác suất.
- **Rule score:** tổng điểm có trọng số, ví dụ trùng phone +60, trùng DOB +20, tên gần giống +15. Đây là thang **chấm điểm do người thiết kế**, không phải xác suất.
- **Calibrated match probability:** ước lượng `P(same entity | evidence, population, model)` đã được kiểm tra hiệu chuẩn trên dữ liệu đánh giá tương ứng.
- **Authoritative evidence:** bằng chứng có thẩm quyền, ví dụ một ràng buộc không thể cùng thực thể được xác minh hợp lệ. Bằng chứng này có thể phủ quyết score.

Một điểm `0,99` **không tự có nghĩa “chắc chắn 99% là cùng một người”** nếu mô hình chưa được hiệu chuẩn. Hơn nữa, xác suất chỉ có ý nghĩa trong **phạm vi nguồn/nhóm/ngữ cảnh** được kiểm thử: phân bố khác, thiếu thông tin khác hoặc label quality khác có thể làm xác suất mất hiệu lực.

### 3.1. Không cho metadata thiếu biến thành bằng chứng âm

Giả sử cặp có:

| Đặc trưng | Hồ sơ A | Hồ sơ B | Diễn giải |
|---|---|---|---|
| Tên | Nguyễn Văn An | Nguyễn V. An | Có dấu hiệu giống; không đủ kết luận |
| Điện thoại | `+84901234567` | `NULL` | **Thiếu bằng chứng**, không phải số khác |
| DOB | `1990-05-12` | `NULL` | Không biết, không phải khác DOB |
| Tenant | T1 | T1 | Có thể so nếu policy cho phép |
| Nguồn | CRM | APP | Hai namespace độc lập |

Nếu bộ chấm điểm lấy trường thiếu làm `0` điểm rồi đẩy cặp xuống vùng `AUTO_NO_LINK`, hệ thống có thể **tách sai những cặp có ít dữ liệu**, đặc biệt ở một nguồn có nhiều trường `NULL`. Cần đánh giá `evidence_ready`, độ phủ đặc trưng và mẫu thiếu theo nguồn trước khi quyết định.

### 3.2. Ràng buộc cứng cần ưu tiên hơn điểm

Ví dụ:

- **Cấm so/ghép xuyên tenant** nếu không có chính sách và quyền xử lý cụ thể.
- Một **verified cannot-link** đã được phê duyệt cấm ghép hai ID dù tên/phone rất giống.
- Khi hai định danh được nguồn có thẩm quyền xác nhận là **hai thực thể khác nhau**, không cho mô hình `0,9999` tự ghép.
- Một cặp có `cannot-link` mâu thuẫn với `strong positive evidence` cần trạng thái **CONFLICT_REVIEW**, không tự chọn phía có score lớn.
- Có thể yêu cầu **ít nhất một bằng chứng dương độc lập, được xác minh** trước khi tự ghép, để tránh merge chỉ dựa vào tên phổ biến.

Các ràng buộc cứng phải có **nguồn, hiệu lực, quyền truy cập, người duyệt và phiên bản**, không dựa vào suy đoán hoặc trường không đáng tin.

## 4. Chính sách hai ngưỡng, ba vùng

Với cặp **chưa cùng entity**, đã qua eligibility và evidence checks, gọi `p` là xác suất match đã hiệu chuẩn:

\[
0 \le p \le 1
\]

Chọn hai ngưỡng:

\[
T_{\text{no-link}} < T_{\text{auto-link}}
\]

Quy tắc minh họa:

\[
\operatorname{decision}(p)=
\begin{cases}
\text{AUTO\_NO\_LINK}, & p\le T_{\text{no-link}}\\
\text{REVIEW}, & T_{\text{no-link}}<p<T_{\text{auto-link}}\\
\text{AUTO\_LINK\_CANDIDATE}, & p\ge T_{\text{auto-link}}
\end{cases}
\]

**Chỉ áp dụng công thức sau khi qua các cổng an toàn.** Có xung đột verified/cannot-link, thiếu metadata hoặc cluster không an toàn thì quyết định được **đẩy về REVIEW/BLOCK** bất kể `p`.

Trong bài, dùng ngưỡng **minh họa**:

```text
T_no_link   = 0.020000
T_auto_link = 0.995000

0.000000 ─── 0.020000 ─────────────── 0.995000 ───── 1.000000
        AUTO_NO_LINK           REVIEW              AUTO_LINK_CANDIDATE
        (không tạo link)      (cần bằng chứng)     (còn cluster gate)
```

Ngưỡng này cố ý có vùng xét duyệt rộng vì **false merge có rủi ro cao**. Một nguồn khác có thể yêu cầu ngưỡng khác sau khi hiệu chỉnh, không sao chép `0,995/0,02` như “chuẩn ngành”.

### 4.1. Bảng quyết định cụ thể

| Cặp | `p` | Bằng chứng | Đã cùng entity? | Kết quả |
|---|---:|---|---|---|
| A–B | 0,998 | Đủ, có bằng chứng dương mạnh, cluster an toàn | Chưa | **AUTO_LINK_CANDIDATE** |
| A–C | 0,800 | Đủ nhưng chưa xác quyết | Chưa | **REVIEW** |
| A–D | 0,010 | Đủ, không có mâu thuẫn giữa score và bằng chứng | Chưa | **AUTO_NO_LINK** |
| A–E | 0,999 | Có `verified cannot-link` | Chưa | **AUTO_NO_LINK_BY_RULE / BLOCK** |
| A–F | 0,999 | Thiếu một bằng chứng bắt buộc để tự ghép | Chưa | **REVIEW** |
| A–G | 0,010 | Đủ | **Đã cùng entity** | **SPLIT_REVIEW**, không tự unmerge |
| A–H | 0,999 | `cannot-link` đã xác minh | **Đã cùng entity** | **SPLIT_REVIEW / INCIDENT** |
| A–I | `NULL` | Không thể tính do nguồn thiếu | Chưa | **UNKNOWN/REVIEW**, không phải auto no-link |

**Giải thích:** `AUTO_LINK_CANDIDATE` có nghĩa cặp vượt **ngưỡng đầu vào** để thử ghép; còn phải đánh giá **cluster transitivity, cannot-link của toàn nhóm, lịch sử và quyền công bố** trước khi commit. Một cặp `p=0,998` không tự được liên kết nếu nó khiến cluster chứa hai thực thể đã xác minh khác nhau.

### 4.2. Không có ứng viên ≠ tự động no-link

Một cặp không được blocking tạo ra sẽ **không có `p`**. Nếu pipeline đánh dấu mọi cặp ngoài candidate set là `NON_MATCH`, có thể bỏ sót:

- Một người đổi số điện thoại.
- Hai nguồn thiếu trường so khớp.
- Dữ liệu tên có cách viết khác hoặc không cùng thời điểm.
- Một blocking rule quá hẹp, không bao phủ nhóm thiểu số hoặc nguồn mới.

Cần đo **blocking recall**, `no_candidate_record_pct` và review/đường xử lý riêng cho nguồn không đủ bằng chứng. Quyết định tự không-ghép chỉ được áp dụng khi **cặp đã được đánh giá** theo hợp đồng và xác suất/điều kiện đáng tin.

## 5. Chọn ngưỡng dựa trên hậu quả sai thay vì cảm giác

### 5.1. Hai loại lỗi có chi phí khác nhau

- **False merge (FP):** hai thực thể khác nhau bị gắn chung global ID. Có thể trộn quyền, dữ liệu cá nhân, giao dịch hoặc quyết định hạn mức.
- **Missed link (FN):** hai hồ sơ của cùng thực thể không được liên kết. Có thể đếm dư khách hàng, làm trải nghiệm kém, bỏ sót tổng hợp hành vi.
- **Review cost:** thời gian và chi phí thẩm định, độ trễ quyết định, nguy cơ người đánh giá sai.
- **Split/restatement cost:** phục hồi các consumer, sửa key map, chốt lại báo cáo và giải trình sự cố khi phát hiện ghép nhầm.

Nếu false merge nghiêm trọng hơn, `T_auto_link` thường phải **cao hơn**; nhưng ngưỡng tăng sẽ đẩy nhiều cặp sang **REVIEW** và có thể làm giảm recall của luồng tự động. Không thể tối ưu chỉ một chỉ số.

### 5.2. Mô hình chi phí quyết định

Nếu `p` là **xác suất đã hiệu chuẩn** và tạm giả định:

- `C_FP`: chi phí ghép nhầm hai thực thể khác nhau.
- `C_FN`: chi phí không liên kết hai hồ sơ thật sự cùng thực thể.
- `C_review`: chi phí đưa cặp đi thẩm định (chưa tính sai sót người đánh giá).

Khi đó chi phí kỳ vọng minh họa của từng hành động:

\[
E[\text{merge}] = (1-p)\,C_{FP}
\]

\[
E[\text{no-link}] = p\,C_{FN}
\]

\[
E[\text{review}] \approx C_{\text{review}}
\]

Giả sử **đơn vị chi phí quy ước**, không phải tiền thị trường:

```text
C_FP     = 1000
C_FN     = 100
C_review = 6
```

| `p` | `E[merge]` | `E[no-link]` | `E[review]` | Cách hiểu |
|---:|---:|---:|---:|---|
| 0,998 | 2 | 99,8 | 6 | Ghép có chi phí thấp **nếu đủ mọi gate** |
| 0,990 | 10 | 99 | 6 | Xét duyệt rẻ hơn tự ghép |
| 0,020 | 980 | 2 | 6 | Không ghép cặp chưa link có chi phí thấp |

Điểm này giúp **giải thích logic** của hai ngưỡng. Ngưỡng thực tế còn phụ thuộc **chi phí phân nhóm, lỗi review, tính tuân thủ, rủi ro theo cluster và năng lực vận hành**; tối ưu kỳ vọng trong một mô hình đơn giản không thể tự thay thế trách nhiệm phê duyệt nghiệp vụ.

### 5.3. Không chuyển chi phí cặp sang cluster một cách máy móc

Nếu A liên kết B, B liên kết C nhưng A và C bị xác minh **không thể cùng người**, việc thêm cạnh B–C có thể làm **false merge toàn cluster**. Chi phí dự kiến của một cạnh phụ thuộc **kích thước cluster, số consumer và dữ liệu đã công bố**, không chỉ xác suất của cặp.

Vì vậy, ở bước **auto-link execution**, phải kiểm tra các ràng buộc trên **hợp của hai cluster**, không chỉ `p(A,B)`. Cluster lớn, có giao dịch nhạy cảm hoặc conflicting identifiers phải ưu tiên **review/bảo vệ quyền truy cập**.

## 6. Hiệu chỉnh điểm trước khi tin ngưỡng

### 6.1. Calibrated probability không phải tên cột đẹp

Để kiểm chứng mô hình `p=0,90` có hợp lý không, lấy tập cặp được đánh giá độc lập thuộc vùng điểm gần 0,90, rồi xem tỷ lệ **thực sự MATCH** có gần 90% hay không. Có thể dùng:

- Reliability diagram theo các bin xác suất.
- Brier score hoặc log loss với nhãn đã kiểm chứng.
- Calibration theo nguồn, tenant/phân khúc, độ thiếu dữ liệu và thời gian.
- So sánh calibration giữa kỳ huấn luyện, tập kiểm định và dữ liệu sau deploy.

Phân lớp cân bằng artificial hoặc lấy phần lớn nhãn từ vùng `REVIEW` có thể khiến xác suất **không đại diện tần suất cặp MATCH trong production**. Hiệu chỉnh cần xét **base rate** và cách lấy mẫu, không mặc định điểm từ mô hình là xác suất chuẩn.

### 6.2. Train/validation/test cần tránh rò rỉ thực thể

Một cặp `(A,B)` ở train và `(A,C)` ở test vẫn có thể rò rỉ nếu A là cùng một thực thể và dữ liệu liên kết rất giống. Với entity matching:

1. Tách dữ liệu theo **global entity / connected components / thời gian hoặc nguồn** tùy mục tiêu kiểm thử, thay vì chia ngẫu nhiên từng cặp đơn lẻ.
2. Định nghĩa gold labels bằng chứng/nhân sự có quy trình phân xử.
3. Tách **REVIEW**, `UNDECIDABLE` và chưa được gán nhãn khỏi các nhãn thật sự `NON_MATCH`.
4. Đánh giá theo các nhóm có thiếu trường, nguồn mới, khách đổi số, tên phổ biến, địa chỉ dùng chung.
5. Giữ một tập test chưa đụng tới khi lựa chọn ngưỡng; hiệu chỉnh trên validation, báo kết quả trên holdout.
6. Kiểm tra sau deploy bằng shadow scoring và lấy mẫu ngẫu nhiên/stratified từ **cả ba vùng**, không chỉ những cặp nhân viên đã review.

Chọn ngưỡng tốt trên chính bộ dữ liệu dùng để tối ưu có thể **quá khớp**. Cần báo khoảng tin cậy và số mẫu, đặc biệt khi sai false merge rất hiếm nhưng ảnh hưởng nghiêm trọng.

## 7. Ví dụ định lượng: tỷ lệ tự động và lỗi còn lại

Giả sử có **10.000 cặp ứng viên** được gán nhãn độc lập để đánh giá **cả ba vùng quyết định**. Cặp ngoài candidate set không nằm trong ví dụ này.

| Vùng quyết định | Số cặp | MATCH thật | NON_MATCH thật |
|---|---:|---:|---:|
| **AUTO_LINK_CANDIDATE** sau pair gates | 450 | 448 | 2 |
| **AUTO_NO_LINK** | 6.500 | 5 | 6.495 |
| **REVIEW** | 3.050 | 100 | 2.950 |
| **Tổng** | **10.000** | **553** | **9.447** |

Từ bảng:

```text
Auto-decision coverage
  = (450 + 6500) / 10000 = 69,50%

Review rate
  = 3050 / 10000 = 30,50%

Precision của các cặp đề xuất tự link
  = 448 / 450 ≈ 99,5556%

False merge pair count (nếu auto link đều được commit)
  = 2 / 450 = 0,4444% trong nhóm đề xuất link

Negative predictive value của auto-no-link
  = 6495 / 6500 ≈ 99,9231%

Missed matches trong vùng auto-no-link
  = 5 / 6500 ≈ 0,0769% trong nhóm tự không-ghép

Confirmed-link recall hiện tại trên candidate pool
  = 448 / 553 ≈ 81,01%

Nếu tất cả 100 MATCH trong REVIEW được xác minh và ghép đúng,
candidate-pool recall tối đa khi đó
  = (448 + 100) / 553 ≈ 99,10%
```

**Bài học:** Precision 99,56% vẫn để lọt **2 false merges** nếu phát hành tất cả cặp tự link. Với dữ liệu quyền truy cập, đây có thể là **rủi ro không thể chấp nhận**, cần cổng cluster/verified-evidence, ngưỡng cao hơn hoặc human approval. Tương tự, vùng tự không-ghép có **5 cặp MATCH thật bị bỏ sót**, và review backlog vẫn chứa **100 MATCH** chưa giải quyết.

Các tỷ lệ trên **không phải end-to-end recall của toàn hệ thống** vì chưa tính cặp match thật bị bỏ ngay trong blocking. Tỉ lệ false merge ở **mức cluster** cũng không bằng `2/450` một cách máy móc: một cạnh sai có thể làm gộp nhiều hồ sơ.

### 7.1. Khi tập nhãn không hoàn chỉnh

Trong thực tế thường không có gold label cho mọi cặp. Nếu chỉ nhân viên review gán nhãn **3.050 cặp REVIEW** mà không kiểm tra vùng auto-link và auto-no-link, **không thể** suy rằng hai vùng tự động có lỗi bằng 0.

Thiết kế lấy mẫu đánh giá:

- Lấy mẫu ngẫu nhiên hoặc **phân tầng có xác suất lấy mẫu biết trước** từ mỗi vùng auto-link, auto-no-link và review.
- Lấy bổ sung nhóm rủi ro cao, nhưng báo cáo riêng hoặc dùng **trọng số lấy mẫu phù hợp** khi ước lượng toàn tập.
- Kiểm tra nhiều nguồn, nhóm tên phổ biến, thiếu DOB/phone, những thời điểm chuyển đổi version.
- Đảm bảo nhãn do người đánh giá **không dựa đơn thuần vào output mô hình**; phân xử bất đồng.
- Công bố `labeled_count`, `unlabeled_count`, độ bao phủ, sai số/CI và phân bố review theo nguồn.

Không ghi một giá trị precision “99,9%” nếu chưa nêu rõ **mẫu, phạm vi và phương pháp gán nhãn**.

## 8. Ngưỡng cho một cặp khác ngưỡng cho split một cluster

### 8.1. Tại sao một điểm thấp không đủ để tách?

Giả sử cluster hiện tại chứa A, B, C:

```text
A ── MATCH được xác minh ── B
                            │
                            └── MATCH có bằng chứng ── C

Mô hình mới chấm p(A,C) = 0.01.
```

`p(A,C)=0,01` không chứng minh quan hệ A–B hay B–C sai: có thể A/C thiếu cùng đặc trưng hoặc model không hiểu lịch sử. Mô hình pairwise **không bảo đảm tính bắc cầu của dự đoán**. Không được tự xóa C hoặc cấp lại entity ID chỉ từ điểm thấp của một cặp.

### 8.2. Chính sách xử lý liên kết đã tồn tại

Tách ba hành động:

1. **KEEP_EXISTING_LINK:** chưa có bằng chứng đủ để thay đổi quan hệ đã công bố.
2. **SPLIT_REVIEW:** phát hiện score rất thấp, verified cannot-link hoặc mâu thuẫn nghiêm trọng; đóng băng merge mới và điều tra cluster.
3. **APPROVED_SPLIT:** sau phân xử, tính lại đồ thị liên kết và thực hiện việc tách với version, lineage, transaction/restatement.

Nếu tổ chức thật sự muốn **tự động split**, cần một **policy riêng, nghiêm ngặt hơn** và thường có điều kiện:

- Có **bằng chứng chắc chắn, đáng tin và có hiệu lực** rằng một phần liên kết đã sai, không chỉ score thấp.
- Có thể xác định **những cạnh sẽ thu hồi** mà không phá liên kết xác minh khác.
- Đã mô phỏng **phân vùng cluster sau tách**, không còn cannot-link/mâu thuẫn.
- Có bản đồ **source record → global entity ID** cũ/mới và cách chuyển fact.
- Có cơ chế **two-phase/transactional publication**, kiểm tra quyền và consumer, rollback/split reversal.
- Đã được chủ dữ liệu phê duyệt các trường hợp **không cần người xét duyệt**, kèm rủi ro và audit.

Trong bài thực hành, **không tự động split**: các tình huống phát hiện từ score đều tạo `SPLIT_REVIEW`. Điều này bảo vệ dữ liệu downstream và làm rõ rằng tự **no-link** một candidate **không phải** tự **unmerge**.

### 8.3. Quy tắc cần xét duyệt hiện hữu có thể khác ngưỡng no-link

Ví dụ chọn:

```text
T_no_link = 0.020000      -- cặp CHƯA liên kết
T_link    = 0.995000      -- cặp CHƯA liên kết
T_split_review = 0.050000 -- cặp ĐÃ liên kết; chuyển review, KHÔNG tách
```

Ngưỡng `0,05` chỉ giúp **phát hiện liên kết hiện hữu đáng kiểm tra**, không có nghĩa việc split đã được phép. Ngưỡng này có thể phải thay đổi theo thời gian hiệu lực, độ tin cậy dữ liệu mới và chi phí xét duyệt.

## 9. PostgreSQL: lưu điểm cặp và policy có phiên bản

Các ví dụ dùng **PostgreSQL 15+** và giả định một tập **cặp ứng viên đã được chuẩn hóa thứ tự**, chỉ một dòng cho mỗi cặp trong một evaluation. Các định danh nguồn là giá trị giả định; không lưu PII như tên, điện thoại trực tiếp vào nhãn metric cardinality cao.

### 9.1. Bảng policy

```sql
CREATE TABLE dq_match_policy (
    policy_version TEXT PRIMARY KEY,
    auto_no_link_max NUMERIC(7,6) NOT NULL,
    auto_link_min NUMERIC(7,6) NOT NULL,
    existing_link_review_max NUMERIC(7,6) NOT NULL,
    policy_owner TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    CHECK (
        auto_no_link_max >= 0
        AND auto_no_link_max < auto_link_min
        AND auto_link_min <= 1
    ),
    CHECK (
        existing_link_review_max >= 0
        AND existing_link_review_max <= 1
    )
);

-- Các giá trị chỉ dùng cho ví dụ, không phải ngưỡng chuẩn ngành.
INSERT INTO dq_match_policy (
    policy_version, auto_no_link_max, auto_link_min,
    existing_link_review_max, policy_owner, approved_at
)
VALUES (
    'demo-v1', 0.020000, 0.995000,
    0.050000, 'DATA_STEWARD',
    '2026-12-01T00:00:00Z'::TIMESTAMPTZ
);
```

Trong production cần thêm `valid_from/valid_to`, tenant/segment/consumer scope, reviewer/approval ID, model compatibility và chính sách override. **Không sửa đè các giá trị của `demo-v1` sau khi đã dùng để ra quyết định**; tạo version mới để tái lập kết quả.

### 9.2. Bảng điểm ứng viên

```sql
CREATE TABLE dq_pair_score (
    evaluation_id TEXT NOT NULL,
    pair_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    left_source TEXT NOT NULL,
    left_source_id TEXT NOT NULL,
    right_source TEXT NOT NULL,
    right_source_id TEXT NOT NULL,
    calibrated_match_probability NUMERIC(7,6),
    evidence_ready BOOLEAN NOT NULL,
    strong_positive_evidence BOOLEAN NOT NULL,
    hard_cannot_link BOOLEAN NOT NULL,
    currently_linked BOOLEAN NOT NULL,
    cluster_safe BOOLEAN NOT NULL,
    policy_version TEXT NOT NULL
        REFERENCES dq_match_policy(policy_version),
    model_version TEXT NOT NULL,
    blocking_version TEXT NOT NULL,
    PRIMARY KEY (evaluation_id, pair_id),
    CHECK (
        calibrated_match_probability IS NULL
        OR calibrated_match_probability BETWEEN 0 AND 1
    )
);
```

**Điều kiện tiền đề trước khi dùng bảng:**

1. `pair_id` phải là khóa cặp **không phụ thuộc thứ tự A/B**, tạo từ định danh có namespace; có unique constraint và không nhân cặp bởi nhiều blocking passes.
2. Hai record thuộc **cùng phạm vi được phép liên kết**. Khác tenant hoặc cấm dùng thuộc tính nhạy cảm phải được chặn **trước** khi tạo score; `hard_cannot_link` cũng chứa các bằng chứng phủ quyết đã phê duyệt.
3. `calibrated_match_probability` chỉ được dùng với `model_version` có kiểm chứng hiệu chuẩn trong phân khúc tương ứng.
4. `evidence_ready` là trạng thái **đủ thông tin và kiểm tra nguồn đạt**; `strong_positive_evidence` được xác định bởi quy tắc có version.
5. `currently_linked` và `cluster_safe` phải được tính từ **entity map snapshot phù hợp thời điểm evaluation**. Cờ `cluster_safe` trong bảng chỉ là **precheck**, phải kiểm tra lại trong giao dịch thật khi commit merge.
6. `evaluation_id` gắn với `as_of`, snapshot dữ liệu, gold label version khi có và người/ứng dụng sở hữu. Không tự ghép hai evaluation khác nhau bằng cùng `pair_id`.

## 10. SQL: phân loại cặp bằng gate trước, ngưỡng sau

Truy vấn trả về **đề xuất quyết định**, không trực tiếp sửa global entity ID.

```sql
-- $1: evaluation_id đã chốt.
WITH classified AS (
    SELECT
        s.evaluation_id,
        s.pair_id,
        s.tenant_id,
        s.policy_version,
        s.model_version,
        s.calibrated_match_probability,
        CASE
            -- Liên kết hiện hữu có bằng chứng phủ quyết:
            WHEN s.hard_cannot_link AND s.currently_linked
                THEN 'SPLIT_REVIEW'
            -- Cặp chưa liên kết có phủ quyết đã xác minh:
            WHEN s.hard_cannot_link
                THEN 'AUTO_NO_LINK_RULE'
            -- Không xóa link đang có chỉ vì thiếu/đổi score:
            WHEN s.currently_linked
             AND (
                NOT s.evidence_ready
                OR s.calibrated_match_probability IS NULL
                OR s.calibrated_match_probability
                    <= p.existing_link_review_max
             )
                THEN 'SPLIT_REVIEW'
            WHEN s.currently_linked
                THEN 'KEEP_EXISTING_LINK'
            -- Cặp chưa link, không đủ bằng chứng:
            WHEN NOT s.evidence_ready
              OR s.calibrated_match_probability IS NULL
                THEN 'REVIEW'
            -- Tín hiệu dương mạnh trái ngược score thấp:
            WHEN s.strong_positive_evidence
             AND s.calibrated_match_probability
                    <= p.auto_no_link_max
                THEN 'REVIEW_CONFLICT'
            -- Ngưỡng tự ghép chỉ tạo ứng viên để commit:
            WHEN s.calibrated_match_probability
                    >= p.auto_link_min
             AND s.strong_positive_evidence
             AND s.cluster_safe
                THEN 'AUTO_LINK_CANDIDATE'
            -- Tự không-link cặp CHƯA có quan hệ:
            WHEN s.calibrated_match_probability
                    <= p.auto_no_link_max
                THEN 'AUTO_NO_LINK_SCORE'
            ELSE 'REVIEW'
        END AS proposed_action
    FROM dq_pair_score AS s
    JOIN dq_match_policy AS p
      ON p.policy_version = s.policy_version
    WHERE s.evaluation_id = $1
)
SELECT *
FROM classified
ORDER BY tenant_id, pair_id;
```

### 10.1. Thứ tự điều kiện là một phần của hợp đồng

- `hard_cannot_link` được xử lý **trước** score: p rất cao không đủ để vượt quy tắc phủ quyết.
- `currently_linked` được xử lý **trước** hai ngưỡng của cặp mới: không thực hiện `AUTO_NO_LINK_SCORE` với cặp đã cùng global ID.
- `evidence_ready=FALSE` hoặc score `NULL` không được rơi về no-link chỉ vì thiếu thuộc tính.
- `strong_positive_evidence=TRUE` nhưng điểm cực thấp tạo **REVIEW_CONFLICT**, tránh tự quyết khi bằng chứng và mô hình không thống nhất.
- `cluster_safe=FALSE` chặn auto-link, chuyển vùng xét duyệt.
- `AUTO_LINK_CANDIDATE` không phải cập nhật bảng `entity_link_history`; **execution layer** phải kiểm tra lại cluster consistency và idempotency trong transaction.

Khi cặp có score cao nhưng không có `strong_positive_evidence`, truy vấn trả **REVIEW**. Điều này có thể giảm automation rate nhưng bảo vệ khỏi tự ghép chỉ vì tên/địa chỉ phổ biến.

### 10.2. Không dùng `GREATEST` để che score `NULL`

Một phép `COALESCE(calibrated_match_probability, 0)` sẽ biến **không đo được** thành `0`, đẩy cặp qua `AUTO_NO_LINK_SCORE`. Đây là lỗi DQ: thiếu bằng chứng không giống bằng chứng không trùng.

Nếu model không tính được điểm hoặc mất một nguồn thuộc tính, cần ghi **`UNKNOWN_SCORE`, `MISSING_FEATURE` hoặc `REVIEW`** với reason code cụ thể và theo dõi metric riêng.

## 11. SQL: số quyết định, review backlog và đánh giá có nhãn

### 11.1. Lưu kết quả có dấu vết

Một bảng kết quả tác nghiệp minh họa:

```sql
CREATE TABLE dq_pair_decision (
    evaluation_id TEXT NOT NULL,
    pair_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    proposed_action TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    evidence_ref TEXT,
    PRIMARY KEY (evaluation_id, pair_id),
    CHECK (proposed_action IN (
        'AUTO_LINK_CANDIDATE', 'AUTO_NO_LINK_RULE',
        'AUTO_NO_LINK_SCORE', 'REVIEW', 'REVIEW_CONFLICT',
        'SPLIT_REVIEW', 'KEEP_EXISTING_LINK'
    ))
);
```

Trong hệ thống thực tế, quyết định **được đề xuất** và quyết định **đã được executor/human phê duyệt** là hai lớp khác nhau: cần lưu thêm `execution_status`, `actor`, `reviewer_id`, `override_reason`, `source_snapshot_id` và `supersedes_decision_id`. Bảng trên chỉ là kết quả đề xuất tại một evaluation. Nếu chạy lại cùng version, dùng idempotency key; khi đổi policy thì lưu run/evaluation mới, không cập nhật đè audit.

### 11.2. Đếm theo loại hành động

```sql
SELECT
    proposed_action,
    COUNT(*) AS pair_count
FROM dq_pair_decision
WHERE evaluation_id = $1
GROUP BY proposed_action
ORDER BY pair_count DESC;
```

Kết hợp bảng này với quy mô candidate pool đã chốt để tính:

```text
auto_link_candidate_pct =
    100 × count(AUTO_LINK_CANDIDATE) / assessed_candidate_pairs

auto_no_link_pct =
    100 × count(AUTO_NO_LINK_RULE or AUTO_NO_LINK_SCORE)
        / assessed_candidate_pairs

review_backlog_pct =
    100 × count(REVIEW, REVIEW_CONFLICT, SPLIT_REVIEW)
        / assessed_candidate_pairs
```

Khi đánh giá theo hướng sản phẩm, nên tách **cặp mới** và **cặp đã link** khỏi cùng một mẫu số. `KEEP_EXISTING_LINK` không phải một quyết định merge mới; `SPLIT_REVIEW` có chi phí và hậu quả khác `REVIEW` trên cặp chưa link.

### 11.3. Đối soát với gold labels

Giả sử `dq_pair_gold_label(evaluation_id,pair_id,gold_label,adjudicated_at)` lưu nhãn `MATCH` hoặc `NON_MATCH` do quy trình phân xử độc lập tạo ra. Truy vấn dưới đây **chỉ đo trên cặp có gold label**, không suy ra kết quả trên các cặp chưa đánh giá.

```sql
SELECT
    d.proposed_action,
    COUNT(*) AS labeled_pairs,
    COUNT(*) FILTER (
        WHERE g.gold_label = 'MATCH'
    ) AS gold_matches,
    COUNT(*) FILTER (
        WHERE g.gold_label = 'NON_MATCH'
    ) AS gold_nonmatches
FROM dq_pair_decision AS d
JOIN dq_pair_gold_label AS g
  ON g.evaluation_id = d.evaluation_id
 AND g.pair_id = d.pair_id
WHERE d.evaluation_id = $1
  AND g.gold_label IN ('MATCH', 'NON_MATCH')
GROUP BY d.proposed_action
ORDER BY d.proposed_action;
```

Với `AUTO_LINK_CANDIDATE`, `gold_nonmatches` là **false-link candidates**; với `AUTO_NO_LINK_SCORE` hoặc `AUTO_NO_LINK_RULE`, `gold_matches` là **missed matches** nếu hệ thống thực sự không liên kết. `REVIEW` không nên tự tính là NON_MATCH khi reviewer chưa có quyết định.

Để đánh giá toàn bộ production khi gold labels chỉ là mẫu, cần lưu **phương pháp chọn mẫu, xác suất chọn và trọng số**. Không lấy tỷ lệ trên mẫu chỉ chứa cặp nghi ngờ mà tuyên bố tỷ lệ sai toàn hệ thống. Dữ liệu chưa nhãn phải xuất hiện trong báo cáo `unlabeled_pairs` và tình trạng kiểm chứng.

### 11.4. Đo theo nguồn, phân khúc và thời gian

Ngoài chỉ số tổng, tách:

- `source_pair`: CRM↔APP, ERP↔CRM, v.v.
- `tenant` và phân khúc được phép, tránh trộn dữ liệu không thể so sánh.
- `blocking_version`, `model_version`, `policy_version`, `run_mode`.
- Có/không có email, phone, DOB; độ tuổi dữ liệu và source confidence.
- Các mức điểm sát `T_no_link` hoặc `T_auto_link`.
- Cluster size, number of strong cannot-link conflicts, số consumer bị ảnh hưởng.
- `review_queue_age_p95`, `adjudication_agreement` và tỷ lệ `UNDECIDABLE`.

Một ngưỡng dùng tốt cho nhóm có identifier mạnh không nhất thiết phù hợp nhóm chỉ có tên/địa chỉ. Nếu áp chính sách theo segment, mỗi segment phải có **đủ dữ liệu kiểm chứng, quyền sử dụng và version**; đừng tạo nhiều ngưỡng tùy tiện chỉ để nâng automation rate.

## 12. Java 17+: áp cùng logic policy mà không cho score vượt gate

Ví dụ Java dưới đây tách **điều kiện đủ tư cách**, **liên kết hiện hữu**, **ràng buộc phủ quyết**, **bằng chứng** và **ngưỡng điểm**. Dùng `BigDecimal` để so chính xác các ngưỡng cấu hình; việc lưu score bằng kiểu decimal **không tự chứng minh score đã được hiệu chuẩn**.

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class EntityMatchDecisionGate {
    public enum Action {
        AUTO_LINK_CANDIDATE,
        AUTO_NO_LINK_RULE,
        AUTO_NO_LINK_SCORE,
        REVIEW,
        REVIEW_CONFLICT,
        SPLIT_REVIEW,
        KEEP_EXISTING_LINK
    }

    public record Policy(
        BigDecimal noLinkMax,
        BigDecimal autoLinkMin,
        BigDecimal existingLinkReviewMax
    ) {
        public Policy {
            Objects.requireNonNull(noLinkMax);
            Objects.requireNonNull(autoLinkMin);
            Objects.requireNonNull(existingLinkReviewMax);

            BigDecimal zero = BigDecimal.ZERO;
            BigDecimal one = BigDecimal.ONE;
            if (noLinkMax.compareTo(zero) < 0
                    || noLinkMax.compareTo(autoLinkMin) >= 0
                    || autoLinkMin.compareTo(one) > 0
                    || existingLinkReviewMax.compareTo(zero) < 0
                    || existingLinkReviewMax.compareTo(one) > 0) {
                throw new IllegalArgumentException(
                    "Invalid matching policy thresholds"
                );
            }
        }
    }

    public record Pair(
        String pairId,
        BigDecimal probability,
        boolean evidenceReady,
        boolean strongPositiveEvidence,
        boolean hardCannotLink,
        boolean currentlyLinked,
        boolean clusterSafe
    ) {}

    public record Decision(Action action, String reasonCode) {}

    public static Decision evaluate(Pair p, Policy policy) {
        Objects.requireNonNull(p);
        Objects.requireNonNull(policy);

        // Cặp phải được tạo từ namespace/tenant đã được phép.
        // Nếu không, tầng upstream trả NOT_ELIGIBLE; không
        // chạy mô hình và không truyền PII trái phạm vi.
        if (p.pairId() == null || p.pairId().isBlank())
            throw new IllegalArgumentException("Missing pair key");

        BigDecimal score = p.probability();
        if (score != null &&
                (score.compareTo(BigDecimal.ZERO) < 0
                 || score.compareTo(BigDecimal.ONE) > 0)) {
            throw new IllegalArgumentException("Score out of range");
        }

        if (p.hardCannotLink()) {
            return new Decision(
                p.currentlyLinked()
                    ? Action.SPLIT_REVIEW
                    : Action.AUTO_NO_LINK_RULE,
                "VERIFIED_CANNOT_LINK"
            );
        }

        if (p.currentlyLinked()) {
            if (!p.evidenceReady() || score == null
                    || score.compareTo(
                        policy.existingLinkReviewMax()) <= 0) {
                return new Decision(
                    Action.SPLIT_REVIEW,
                    "EXISTING_LINK_NEEDS_REVIEW"
                );
            }
            return new Decision(
                Action.KEEP_EXISTING_LINK, "NO_CHANGE"
            );
        }

        if (!p.evidenceReady() || score == null)
            return new Decision(
                Action.REVIEW, "INSUFFICIENT_EVIDENCE"
            );

        if (p.strongPositiveEvidence()
                && score.compareTo(policy.noLinkMax()) <= 0) {
            return new Decision(
                Action.REVIEW_CONFLICT,
                "POSITIVE_EVIDENCE_VS_LOW_SCORE"
            );
        }

        if (score.compareTo(policy.autoLinkMin()) >= 0
                && p.strongPositiveEvidence()
                && p.clusterSafe()) {
            return new Decision(
                Action.AUTO_LINK_CANDIDATE, "HIGH_CONFIDENCE"
            );
        }

        if (score.compareTo(policy.noLinkMax()) <= 0)
            return new Decision(
                Action.AUTO_NO_LINK_SCORE, "LOW_CONFIDENCE"
            );

        return new Decision(
            Action.REVIEW, "GRAY_ZONE_OR_CLUSTER_RISK"
        );
    }

    public static void main(String[] args) {
        Policy policy = new Policy(
            new BigDecimal("0.020000"),
            new BigDecimal("0.995000"),
            new BigDecimal("0.050000")
        );

        Pair newCandidate = new Pair(
            "T1:CRM-1|APP-9",
            new BigDecimal("0.998000"),
            true, true, false, false, true
        );
        System.out.println(
            evaluate(newCandidate, policy).action()
        ); // AUTO_LINK_CANDIDATE

        Pair lowScoringExisting = new Pair(
            "T1:CRM-2|APP-7",
            new BigDecimal("0.010000"),
            true, false, false, true, true
        );
        System.out.println(
            evaluate(lowScoringExisting, policy).action()
        ); // SPLIT_REVIEW, KHÔNG tự split

        Pair cannotLink = new Pair(
            "T1:CRM-3|APP-8",
            new BigDecimal("0.999000"),
            true, true, true, false, true
        );
        System.out.println(
            evaluate(cannotLink, policy).action()
        ); // AUTO_NO_LINK_RULE
    }
}
```

**Các giới hạn cần hiểu:**

- Java nhận một `Pair` đã được upstream kiểm tra **quyền so khớp, tenant, key source và candidate dedup**; không tự tìm ứng viên hay phân quyền truy cập PII.
- `probability` phải đến từ mô hình đã được kiểm chứng hiệu chuẩn. Code không huấn luyện, hiệu chỉnh hoặc kiểm tra model drift.
- `AUTO_LINK_CANDIDATE` chưa cập nhật bảng global entity; executor phải **kiểm tra lại cluster safety tại thời điểm commit** và ghi audit/transaction idempotent.
- `SPLIT_REVIEW` chỉ mở quy trình điều tra: **không thu hồi các cạnh hiện hữu** trong hàm này.
- `hardCannotLink` là thông tin có chứng cứ/nguồn kiểm chứng, không phải một flag ngẫu nhiên do model suy ra.
- Với các trường hợp `UNKNOWN` do nguồn tham chiếu chưa sẵn sàng hoặc kiểm tra quyền lỗi, tầng điều phối nên **dừng và ghi riêng trạng thái**, thay vì truyền `evidenceReady=true` giả.

## 13. Thiết kế hàng đợi xét duyệt và quyết định của con người

Không thể chỉ viết `REVIEW` rồi bỏ đó. Một hàng đợi cần:

```text
review_case_id
evaluation_id, pair_id, tenant_id
source_keys, pair_type, current_link_status
proposed_action, reason_codes
score, score_band, model_version, policy_version
blocking_version, normalizer_version
safe_evidence_refs, source_snapshot_id
created_at, due_at, priority, reviewer_id
review_status, adjudicated_label, reviewed_at
second_reviewer_id, disagreement_resolution
supersedes_decision_id, downstream_impact_ref
```

### 13.1. Ưu tiên theo rủi ro chứ không chỉ gần ngưỡng

Các cặp có thể được xét duyệt trước khi:

- Có **cannot-link conflict** hoặc dấu hiệu false merge của cluster đã công bố.
- Liên quan dữ liệu tài chính, quyền, tuân thủ hoặc quyền riêng tư.
- Một cạnh mới sẽ nối **hai cluster lớn**, có nhiều nguồn và consumer.
- Score sát `T_auto_link` nhưng bằng chứng mạnh chưa đủ.
- Mô hình mới làm thay đổi quyết định đã từng được phê duyệt.
- SLA review hoặc thời hạn cập nhật dashboard sắp quá hạn.

Các cặp chỉ “gần 0,5” không nhất thiết có mức độ ưu tiên cao nhất. Hàng đợi cần **owner, thời gian đáp ứng, giới hạn tồn đọng, escalation và cơ chế rà soát định kỳ**.

### 13.2. Không gán nhãn dựa trên điểm mô hình

Reviewer nên xem **bằng chứng nguồn phù hợp, tính xác thực và thời điểm hiệu lực**, không chỉ thấy p=0,998 rồi xác nhận theo quán tính. Một số trường hợp cần **hai reviewer độc lập** hoặc trọng tài phân xử.

Nhãn nên gồm:

- `MATCH`: có bằng chứng đủ để xác nhận cùng thực thể trong phạm vi đang xét.
- `NON_MATCH`: có bằng chứng đủ để xác nhận khác thực thể.
- `UNDECIDABLE`: chưa có chứng cứ kết luận.
- `NEEDS_SOURCE_CORRECTION`: dữ liệu thiếu/sai, cần nguồn khắc phục.
- `SPLIT_APPROVED` hoặc `SPLIT_REJECTED`: riêng cho liên kết hiện hữu theo quy trình.

Không tự đổi `UNDECIDABLE` thành `NON_MATCH` để huấn luyện; đó có thể làm lệch calibration và tăng missed links.

## 14. Từ đề xuất auto-link đến merge cluster an toàn

Một quy trình thực thi cặp `AUTO_LINK_CANDIDATE` cần tối thiểu:

1. **Xác nhận idempotency:** cặp đã có quyết định/chuyển trạng thái tương ứng chưa? Không ghi trùng do retry.
2. **Khóa/snapshot hóa map hiện hành:** đọc hai global entity IDs với phiên bản ổn định; tránh quyết định trên cluster đã thay đổi ở transaction khác.
3. **Kiểm tra quyền và scope:** tenant/nguồn có được phép đồng nhất không?
4. **Đối chiếu cannot-link ở toàn cluster:** nếu ghép hai nhóm làm vi phạm ràng buộc, dừng và đưa `REVIEW_CONFLICT`.
5. **Kiểm tra bằng chứng dương đã xác minh:** không chỉ score; xem trường nào có thẩm quyền, hiệu lực thời gian.
6. **Kiểm soát kích thước và cấu trúc cluster:** cụm bất thường cần review; không suy tất cả cặp trong cluster là match chính xác.
7. **Ghi link/merge có phiên bản:** actor, decision ID, old/new entity IDs, thời điểm hiệu lực, raw lineage.
8. **Công bố có kiểm soát:** thực hiện qua transaction/outbox hoặc cơ chế tương đương khi nhiều hệ thống; xác minh consumer nhận đúng map.
9. **Đối soát sau merge:** raw record count không thay đổi, source keys vẫn có, số global entities giảm hợp lý, tổng tiền không tự nhân/mất.
10. **Giữ rollback/split path:** có thể phục hồi quyết định khi bằng chứng mới cho thấy false merge.

### 14.1. Không ép connected components khi có bằng chứng phủ quyết

Ví dụ:

```text
A ── high-score ── B ── high-score ── C
 \_________________________________/
        verified CANNOT-LINK A-C
```

Hai cạnh có điểm cao không đủ để gộp A, B, C thành một người. Cần **cluster-level constraint** và khi gặp mâu thuẫn phải dừng, không “lấy phần lớn vote” để loại bỏ bằng chứng mạnh.

### 14.2. Khi phải split, lưu lịch sử gốc và mới

Nếu xác nhận B–C là liên kết sai:

- Đóng decision/cạnh B–C bằng **valid_to** hoặc trạng thái `REVOKED`, **không xóa audit**.
- Tính lại thành phần liên thông theo các cạnh còn hợp lệ và những ràng buộc bắt buộc.
- Xác định các source records chuyển sang entity ID nào; tránh cấp mã mới tùy tiện nếu downstream đã tham chiếu.
- Lưu mapping ID cũ/mới, `split_decision_id`, lý do, bằng chứng, người duyệt.
- Restate các fact/báo cáo/permissions bị ảnh hưởng theo thời điểm hiệu lực.
- Kiểm tra lại số dòng, đối soát doanh thu, quyền và tính duy nhất của link history.

Một lần `split` thành công kỹ thuật **không có nghĩa mọi dữ liệu tiêu thụ trước đó đã được sửa**. Cần theo dõi consumer confirmation và thời gian hoàn tất khắc phục.

## 15. Giám sát ngưỡng, chất lượng và drift

| Metric | Định nghĩa | Rủi ro phát hiện |
|---|---|---|
| `eligible_candidate_pairs` | Cặp có thể kiểm tra trong scope đã chốt | Mẫu số hoạt động đối sánh |
| `score_unknown_pairs` | Cặp thiếu điểm/bằng chứng hợp lệ | Tránh ép thiếu score thành no-link |
| `auto_link_candidate_pairs` | Cặp vượt ngưỡng và pair gates | Tải cho executor/cluster gate |
| `auto_link_committed_pairs` | Cặp được link sau cluster/transaction gate | Kết quả phát hành thực |
| `auto_no_link_pairs` | Cặp được xác định không liên kết | Theo dõi missed links |
| `review_pairs` | Cặp chưa quyết định | Backlog và khả năng phục vụ |
| `split_review_pairs` | Liên kết hiện hữu cần đánh giá | Sớm phát hiện false merges |
| `confirmed_false_merge_pairs` | Cặp ghép nhầm đã xác minh | Chỉ số an toàn |
| `confirmed_missed_links` | Cặp MATCH thật bị auto-no-link/không tìm thấy | Chỉ số bỏ sót |
| `blocking_recall` | Match thật vào candidate pool / match thật trên gold set | Lỗ hổng trước scoring |
| `link_precision` | TP/(TP+FP) trên auto-link được đánh giá | Độ an toàn ghép |
| `auto_no_link_npv` | TN/(TN+FN) trên auto-no-link được đánh giá | Độ tin cậy không ghép |
| `end_to_end_recall` | Match được phát hiện/true matches toàn phạm vi kiểm chứng | Chất lượng tổng pipeline |
| `review_sla_breach` | Case quá hạn review | Rủi ro trì hoãn xử lý |
| `cluster_conflicts` | Cụm vi phạm cannot-link/verified ID | False merge lan truyền |
| `merge_reversal_count` | Số lần phải đảo merge đã công bố | Ổn định quyết định và hậu quả |
| `calibration_error` | Sai lệch giữa p dự đoán và tần suất MATCH có nhãn | Mất hiệu lực ngưỡng |

Đếm **cặp, source records và clusters** riêng. Một source record tham gia nhiều cặp; một false merge pair có thể ảnh hưởng cả cluster. Không cộng ba loại số này thành “số bản ghi lỗi”.

### 15.1. Ngưỡng thay đổi theo thời gian

Khi source thêm trường, thay format tên/phone hoặc đổi chính sách xác minh, phân bố điểm có thể thay đổi. Dashboard nên phân nhóm theo:

- Nguồn, tenant, loại thực thể và nhóm chính sách.
- `blocking_version`, `normalizer_version`, `model_version`, `policy_version`.
- Tỷ lệ thiếu phone/DOB, nguồn không có candidate, tuổi dữ liệu.
- Score histogram, số cặp sát hai ngưỡng, auto/review rates.
- Precision/recall theo mẫu kiểm chứng đủ đại diện, CI, split rate.
- Hệ thống downstream bị ảnh hưởng bởi merge/split.

Cảnh báo một đợt deploy làm auto-link tăng **gấp đôi** không chứng minh thuật toán tốt hơn: có thể đang ghép nhầm hàng loạt. Cần **shadow evaluation** và xem false merge, cannot-link conflicts, cluster size, số source records đã thay đổi entity ID.

## 16. Quy trình thay đổi ngưỡng an toàn

Một bản `policy_v2` cần được kiểm chứng trước khi thay `policy_v1`:

1. **Đóng băng snapshot đánh giá:** giữ danh sách cặp, nguồn, thuộc tính và model/calibration version tương ứng.
2. **Chạy song song:** tính quyết định theo cả hai policy trên **cùng một đầu vào**.
3. **Đếm chuyển trạng thái:** `REVIEW → AUTO_LINK`, `AUTO_NO_LINK → REVIEW`, `AUTO_LINK → REVIEW` và trường hợp liên kết hiện hữu được đẩy `SPLIT_REVIEW`.
4. **Ước lượng false merge/missed link:** dùng nhãn kiểm chứng độc lập, trọng số mẫu và CI; đánh giá theo nhóm nguồn.
5. **Kiểm tra cluster-level dry run:** mô phỏng các merge được đề xuất, đo cannot-link/conflicting IDs, số global IDs thay đổi, consumer impact.
6. **Đánh giá chi phí xét duyệt:** số case đến mỗi ngày, nhân sự, SLA, backlog và ảnh hưởng độ mới của golden dataset.
7. **Phê duyệt:** chủ dữ liệu, owner mô hình và các bên consumer quan trọng duyệt threshold/scope/exception.
8. **Triển khai theo pha:** shadow → canary có kiểm soát → rollout; có nút dừng auto-link khi xuất hiện bất thường.
9. **Giữ audit và phương án rollback:** không sửa kết quả `v1` để biến chúng thành `v2`; nếu phát hiện false merge, đóng băng và split/restatement có chứng cứ.
10. **Giám sát sau phát hành:** theo dõi drift, precision sample, review backlog và rủi ro cluster; rollback khi vượt ngưỡng incident.

Không tối ưu ngưỡng chỉ để nâng tỷ lệ tự động hóa. Mục tiêu là **chất lượng quyết định trong giới hạn rủi ro, độ trễ và chi phí được phép**, không phải số lượt merge nhiều nhất.

## 17. Bài thực hành có đáp án

### 17.1. Bài tập A — Áp ngưỡng và điều kiện cứng

Giả sử:

```text
T_no_link           = 0.020
T_auto_link         = 0.995
T_split_review      = 0.050

Để AUTO_LINK_CANDIDATE:
  evidence_ready = true
  strong_positive_evidence = true
  cluster_safe = true
  hard_cannot_link = false
```

Các cặp sau đều trong phạm vi tenant được phép:

| Cặp | `p` | Có bằng chứng mạnh? | `hard_cannot_link` | Đã link? | Cluster an toàn? |
|---|---:|---|---|---|---|
| P1 | 0,998 | Có | Không | Không | Có |
| P2 | 0,999 | Không | Không | Không | Có |
| P3 | 0,010 | Không | Không | Không | Có |
| P4 | 0,999 | Có | Có | Không | Có |
| P5 | 0,010 | Không | Không | Có | Có |
| P6 | 0,998 | Có | Không | Không | Không |
| P7 | `NULL` | Không xác minh đủ | Không | Không | Có |
| P8 | 0,005 | Có | Không | Không | Có |

**Yêu cầu:** Áp thứ tự điều kiện giống SQL mục 10. Cặp nào được phép tự ghép ngay? Cặp nào phải xét duyệt, và vì sao `P5` không thể tự split?

**Đáp án A:**

| Cặp | Đề xuất | Giải thích |
|---|---|---|
| P1 | **AUTO_LINK_CANDIDATE** | Qua điểm cao và mọi pair gate; vẫn cần executor kiểm tra cluster lúc commit. |
| P2 | **REVIEW** | Score cao nhưng thiếu bằng chứng dương mạnh để tự ghép. |
| P3 | **AUTO_NO_LINK_SCORE** | Cặp chưa link, score thấp, dữ liệu đủ. |
| P4 | **AUTO_NO_LINK_RULE** | Ràng buộc cannot-link phủ quyết score cao. |
| P5 | **SPLIT_REVIEW** | Đã cùng entity, score thấp chỉ kích hoạt điều tra/khôi phục có kiểm toán. |
| P6 | **REVIEW** | Cluster không an toàn, không được tự ghép. |
| P7 | **REVIEW/UNKNOWN** | Thiếu score/bằng chứng; không tự gán non-match. |
| P8 | **REVIEW_CONFLICT** | Bằng chứng dương mạnh nhưng score rất thấp; cần phân xử mâu thuẫn. |

**Không cặp nào trong bảng được “commit merge ngay chỉ bằng score”**: P1 mới là *candidate được phép đưa vào executor*, nơi còn điều kiện lịch sử/transaction và các ràng buộc cluster.

### 17.2. Bài tập B — Tính metric của vùng tự động

Với 10.000 cặp ứng viên đã có nhãn:

| Quyết định | MATCH thật | NON_MATCH thật |
|---|---:|---:|
| Auto-link candidate | 448 | 2 |
| Auto-no-link | 5 | 6.495 |
| Review | 100 | 2.950 |

**Yêu cầu:**

1. Tính tỷ lệ cặp nhận quyết định tự động và tỷ lệ chờ review.
2. Tính precision của auto-link và NPV của auto-no-link.
3. Có bao nhiêu MATCH thật chưa được tự ghép? Có bao nhiêu NON_MATCH bị đề xuất ghép?
4. Có được báo `end-to-end recall = 448/553` của **mọi hồ sơ trong doanh nghiệp** không?
5. Nếu false merge rất nghiêm trọng, bạn sẽ thay đổi gì ngoài việc tăng `T_auto_link`?

**Đáp án B:**

1. Auto-decision = `(450+6500)/10000 = 69,5%`; review = `3050/10000 = 30,5%`.
2. Precision auto-link = `448/450 ≈ 99,56%`; NPV auto-no-link = `6495/6500 ≈ 99,923%`.
3. MATCH thật chưa tự ghép = `5 + 100 = 105`, trong đó **5 bị auto-no-link** và **100 đang review**. NON_MATCH bị đề xuất tự ghép = **2**.
4. **Không.** `448/553≈81,01%` chỉ là **candidate-pool confirmed-link recall ở giai đoạn này**; cần thêm **blocking recall**, việc review được giải quyết và tập nhãn đại diện trước khi đánh giá toàn hệ thống.
5. Bổ sung verified-positive evidence gate, cannot-link toàn cluster, bắt review cluster lớn/rủi ro, tăng chất lượng label/calibration, lấy mẫu auto-link để kiểm chứng và triển khai canary/rollback. Ngưỡng cao hơn không tự sửa mọi false merges nếu dữ liệu nguồn sai hoặc model chưa hiệu chuẩn.

### 17.3. Bài tập C — Phân xử split khi ba hồ sơ đã merge

A, B và C đang cùng `global_entity_id=G1`. Có liên kết A–B với bằng chứng mạnh, B–C do một rule cũ, và bằng chứng được nguồn có thẩm quyền xác nhận rằng A và C **không thể** là cùng một người.

**Yêu cầu:** Nêu quy trình an toàn để xử lý, ít nhất sáu bước. Có được dùng điểm `p(A,C)=0,01` để tự động chia G1 thành hai không?

**Đáp án C:**

1. Gắn **SPLIT_REVIEW/INCIDENT**, tạm dừng merge mới vào G1 và đánh dấu consumer nhạy cảm theo policy.
2. Giữ toàn bộ graph/cạnh, source IDs, versions, evidence và bản đồ nguồn→G1 hiện hành.
3. Xác minh cannot-link có thẩm quyền, hiệu lực thời gian và thông tin B–C; không suy rằng cạnh nào sai chỉ từ p(A,C).
4. Xác định những cạnh phải thu hồi bằng phân xử, có thể cần hai reviewer hoặc owner phê duyệt.
5. Mô phỏng cluster sau khi thu hồi, kiểm tra các verified-match và cannot-link còn lại.
6. Tạo `split_decision_id`, trạng thái cạnh cũ và source→entity mapping mới có hiệu lực theo version.
7. Công bố thay đổi có kiểm soát; restate fact, quyền truy cập, báo cáo và thông báo consumer cần thiết.
8. Đối soát uniqueness, số source records, mapping lịch sử, tổng tiền và nhật ký truy cập; giữ rollback.
9. Theo dõi tác động và nguyên nhân rule cũ gây false merge để cải thiện model và policy.

**Không được tự split G1 chỉ vì `p(A,C)=0,01`.** Đây là điểm của **một cặp**, còn quyết định split là **quyết định về cấu trúc cluster và dữ liệu downstream**.

## 18. Ghi nhớ

**Đặt ngưỡng tự động ghép, tự động tách và cần xét duyệt** đòi hỏi phân biệt rõ: với **cặp chưa liên kết**, sử dụng **ngưỡng thấp cho auto-no-link, ngưỡng cao cho auto-link candidate và vùng giữa để review**; với **liên kết đã tồn tại**, score thấp hoặc cannot-link kích hoạt **xét duyệt split**, không tự hủy global entity ID. Ngưỡng chỉ có ý nghĩa khi score đáng tin, bằng chứng đủ, blocking được đo độ phủ, ràng buộc cứng và cluster an toàn. Luôn theo dõi **precision, missed links, false merges, review backlog, calibration, blocking recall và tác động downstream** theo policy version; lưu raw, nhãn xác minh, lineage, quyết định và lịch sử merge/split để có thể điều tra, sửa sai và phục hồi. Mục tiêu là **đối sánh đúng thực thể trong giới hạn rủi ro đã chấp thuận**, không phải tự động hóa nhiều quyết định nhất.
