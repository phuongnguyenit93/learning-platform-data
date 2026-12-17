# Chọn quy tắc tính điểm khi người trả lời bỏ trống một phần câu hỏi

Trong **DATA_ANALYTICS**, dữ liệu khảo sát thường được dùng để đánh giá trải nghiệm người dùng, phân khúc khách hàng, kiểm định giả thuyết, phân tích thử nghiệm và làm biến đầu vào cho mô hình dự báo. Tuy nhiên, một phiếu khảo sát không phải lúc nào cũng có câu trả lời cho mọi câu hỏi. Nếu người phân tích tự thay chỗ trống bằng 0, lấy trung bình bất kể số câu đã trả lời, hoặc loại hết phiếu chưa hoàn chỉnh mà không kiểm tra, **điểm đo lường có thể thay đổi đáng kể mà không phản ánh một sự thay đổi thật trong trải nghiệm**.

Bài thuộc chương **Đo lường trong khảo sát** này hướng dẫn lựa chọn **quy tắc tính điểm khi người trả lời bỏ trống một phần câu hỏi** (*item-level missingness*): nên yêu cầu trả lời đầy đủ, chấp nhận bao nhiêu câu đã trả lời, có nên chuẩn hóa điểm theo số câu trả lời, khi nào dùng phương pháp điền khuyết và phải báo độ bao phủ như thế nào. Các ví dụ sử dụng khảo sát trải nghiệm gửi liên hệ trên **một nền tảng cho thuê giả định**; mọi mã người trả lời và điểm số đều là **dữ liệu học tập tổng hợp**, không phải thông tin của khách hàng thực.

## 1. Kết quả học tập

Sau bài học, người đọc có thể:

1. Phân biệt **câu bỏ trống**, **không áp dụng vì phân nhánh**, **người chưa hoàn tất thời gian trả lời**, **từ chối**, **không biết** và **phiếu hoàn toàn không tham gia**.
2. Chốt **thang đo, hướng chấm điểm, câu bắt buộc, mẫu số, điều kiện hợp lệ và ngưỡng tối thiểu** trước khi tính một điểm tổng hợp.
3. So sánh **complete-case**, **available-item mean**, **quy đổi tổng điểm theo số câu quan sát** (*prorating*) và các cách **imputation**.
4. Áp dụng quy tắc **ít nhất 4/5 câu** cho thang Likert minh họa, đảo chiều câu hỏi phủ định và tính điểm về thang 0–100.
5. Tính **tỷ lệ thiếu theo người, theo câu, tỷ lệ đủ điều kiện chấm**, đồng thời phân biệt tỷ lệ đó với tỷ lệ phản hồi khảo sát chung.
6. Đánh giá rủi ro **thiếu không ngẫu nhiên**, tính điểm dựa trên số câu quá ít, khác biệt giữa các phân khúc và sai lệch do loại phiếu.
7. Viết mã pandas, R và SQL giữ nguyên dòng người chưa đủ điều kiện tính điểm, tạo trạng thái rõ ràng và đối soát kết quả.
8. Đưa ra quyết định chấm điểm có thể **giải thích, tái lập và kiểm toán**, đồng thời ghi rõ giới hạn khi suy rộng sang dân số lớn hơn.

## 2. Chốt đối tượng đo và “hợp đồng” thang điểm

Giả sử bộ phận phân tích hỏi:

> “Trong nhóm người đã hoàn thành trải nghiệm gửi yêu cầu liên hệ và gửi phiếu khảo sát của kỳ minh họa, **điểm trải nghiệm liên hệ trên thang 0–100** là bao nhiêu, khi có người bỏ trống một hoặc nhiều câu?”

**Điểm trải nghiệm** ở đây là một **chỉ số khảo sát được định nghĩa trong bài**, không phải thang đo tâm lý đã được kiểm định ngoài thực tế.

| Thành phần | Quy định minh họa |
| --- | --- |
| **Đơn vị quan sát** | Một **phiếu của một người** cho một lần trải nghiệm; `respondent_id` duy nhất |
| **Tập đủ điều kiện theo quy trình khảo sát** | 8 phiếu đã được ghi nhận, mọi người được hỏi cùng 5 câu cốt lõi |
| **Đơn vị trả lời** | Mỗi câu có giá trị hợp lệ từ **1 đến 5** hoặc giá trị thiếu |
| **Hướng chỉ số** | Sau khi đảo chiều câu phủ định, **điểm cao hơn = trải nghiệm tích cực hơn** |
| **Số câu cốt lõi** | **5** câu, mỗi câu trọng số bằng nhau |
| **Ngưỡng được chọn để chấm** | Ít nhất **4/5 câu cốt lõi** có điểm hợp lệ |
| **Điểm nền** | Trung bình câu đã trả lời sau đảo chiều, thang **1–5** |
| **Điểm báo cáo** | `(điểm nền - 1) / 4 × 100`, thang **0–100** |
| **Khi chưa đủ câu** | Ghi **`score = NA/NULL`**, có trạng thái và số câu trả lời; không tự điền bằng 0 |
| **Loại kết luận được phép** | Mô tả điểm của **những phiếu đủ điều kiện chấm**; muốn suy rộng phải xem thiên lệch thiếu dữ liệu và cơ chế chọn người trả lời |

Đây là **quy tắc lựa chọn có chủ đích để dạy học**. Nếu doanh nghiệp dùng một bộ câu hỏi chuẩn hóa/được cấp phép có **manual chấm điểm riêng**, phải **tuân thủ tài liệu của bộ thang đo** trước khi chọn quy tắc tùy ý. Ngưỡng 4/5 không phải chuẩn chung cho mọi bảng hỏi: một thang an toàn hoặc tuân thủ có câu trọng yếu có thể không cho phép bỏ câu đó dù đã trả lời đủ số lượng.

### 2.1. Những loại mẫu số thường bị nhầm

- **8 phiếu ghi nhận**: số dòng người trả lời trong ví dụ. Đây **không phải** số người đã được mời tham gia khảo sát.
- **40 lượt câu hỏi được đưa ra**: `8 người × 5 câu`; trong ví dụ cả năm câu đều áp dụng cho cả tám người.
- **30 câu có điểm hợp lệ**: số ô không trống trong các câu cốt lõi.
- **6 phiếu đủ điều kiện tính điểm**: số người đạt quy tắc **ít nhất 4/5**.
- **3 phiếu hoàn chỉnh 5/5**: số người không bỏ câu nào.

Không dùng `30/40 = 75%` để nói “75% người trả lời khảo sát”; đó là **tỷ lệ ô được điền của phần thang đo**. Không dùng `6/8 = 75%` để nói “tỷ lệ tham gia khảo sát”; đó là **tỷ lệ phiếu có thể chấm trong số phiếu đã ghi nhận**. Muốn biết tỷ lệ tham gia, phải có **số lời mời đủ điều kiện** và định nghĩa người tham gia riêng.

## 3. Năm câu Likert và quy tắc đảo chiều

Thang trả lời chung:

| Giá trị thô | Diễn giải |
| ---: | --- |
| 1 | Rất không đồng ý |
| 2 | Không đồng ý |
| 3 | Trung lập |
| 4 | Đồng ý |
| 5 | Rất đồng ý |

Năm câu đều được hỏi **sau khi người dùng đã trải nghiệm gửi liên hệ** để các câu hỏi có cơ sở trả lời:

| Mã | Nội dung tóm tắt | Chiều đo | Điểm khi chấm |
| --- | --- | --- | --- |
| `Q1` | Thông tin liên hệ được trình bày rõ ràng | Thuận | Giữ nguyên `Q1` |
| `Q2` | Thao tác gửi yêu cầu liên hệ thuận tiện | Thuận | Giữ nguyên `Q2` |
| `Q3` | Tôi hài lòng với tốc độ nhận phản hồi | Thuận | Giữ nguyên `Q3` |
| `Q4` | Tôi gặp **nhiều khó khăn** trong quá trình liên hệ | **Nghịch** | **`Q4_scored = 6 - Q4_raw`** |
| `Q5` | Tôi tin tưởng trải nghiệm liên hệ này | Thuận | Giữ nguyên `Q5` |

Với thang 1–5, phép đảo chiều là:

\[
\text{Q4\_scored}=1+5-\text{Q4\_raw}=6-\text{Q4\_raw}.
\]

Nếu người trả lời chọn `Q4_raw = 5` (“rất đồng ý rằng gặp nhiều khó khăn”), điểm sau đảo chiều là **1** — mức trải nghiệm bất lợi. Nếu họ chọn `Q4_raw = 1`, điểm sau đảo chiều là **5**. **Không được biến ô Q4 trống thành `6-0=6`**: chỉ đảo chiều **các câu có trả lời hợp lệ**, và giữ nguyên giá trị thiếu.

**Lưu ý:** các giá trị Likert vốn là dữ liệu có thứ bậc (*ordinal*). Tính trung bình để tạo điểm tổng hợp là **quy ước thực hành** khi thang đo đã được thiết kế và kiểm tra phù hợp; không mặc nhiên chứng minh khoảng cách giữa 1→2 bằng 4→5 về mặt tâm lý. Có thể cần báo thêm phân phối từng câu, median hoặc tỷ lệ đánh giá tích cực thay vì chỉ một điểm số.

## 4. Bộ dữ liệu thực hành: tám phiếu, số câu thiếu khác nhau

Ký hiệu `—` nghĩa là **câu được hỏi nhưng không có điểm hợp lệ**. Đây là dữ liệu giả định, được trình bày theo **giá trị thô trước khi đảo Q4**:

| respondent_id | Q1 | Q2 | Q3 | Q4 raw (nghịch) | Q5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **R01** | 5 | 4 | 4 | 2 | 5 |
| **R02** | 4 | 3 | — | 3 | 4 |
| **R03** | 2 | — | 3 | 4 | 2 |
| **R04** | 5 | — | — | 1 | 5 |
| **R05** | 3 | 3 | 3 | 3 | 3 |
| **R06** | — | — | — | — | — |
| **R07** | 4 | 4 | 5 | 5 | — |
| **R08** | 1 | 2 | 2 | 4 | 1 |

Sau đảo chiều Q4, các quan sát có điểm như sau:

| ID | Q1 | Q2 | Q3 | **Q4 scored** | Q5 | **Số câu có điểm** | **Tổng điểm quan sát** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| R01 | 5 | 4 | 4 | **4** | 5 | **5** | **22** |
| R02 | 4 | 3 | — | **3** | 4 | **4** | **14** |
| R03 | 2 | — | 3 | **2** | 2 | **4** | **9** |
| R04 | 5 | — | — | **5** | 5 | **3** | **15** |
| R05 | 3 | 3 | 3 | **3** | 3 | **5** | **15** |
| R06 | — | — | — | — | — | **0** | **không xác định** |
| R07 | 4 | 4 | 5 | **1** | — | **4** | **14** |
| R08 | 1 | 2 | 2 | **2** | 1 | **5** | **8** |

**Đối soát độ đầy đủ:**

- Tổng số ô thang đo: `8 × 5 = 40`.
- Số ô có điểm hợp lệ: `5+4+4+3+5+0+4+5 = 30`.
- Số ô thiếu: `40-30=10` → **25%** số ô; độ đầy đủ theo ô **75%**.
- Số phiếu **5/5**: **3** (`R01, R05, R08`).
- Số phiếu **4/5**: **3** (`R02, R03, R07`).
- Số phiếu **3/5**: **1** (`R04`).
- Số phiếu **0/5**: **1** (`R06`).

**Không có chuyện tự chuyển `R06` thành 0 điểm trải nghiệm.** Phiếu này không có dữ liệu đo lường trên cả năm câu. Nếu bản ghi tồn tại vì người dùng chỉ cung cấp metadata hoặc đã mở rồi bỏ phần thang đo, nó vẫn quan trọng để theo dõi chất lượng khảo sát, nhưng **chưa thể xác định điểm từ năm câu**.

## 5. Trước khi chấm: phân loại đúng lý do trống

Không phải mọi ô trống trong hệ thống đều là **người trả lời bỏ qua câu được hỏi**. Với một bảng hỏi có phân nhánh, cần phân loại trạng thái ở **grain một người × một câu**:

| Trạng thái | Ví dụ | Có nằm trong bộ câu phải trả lời của người đó? | Cách xử lý ban đầu |
| --- | --- | --- | --- |
| **VALID** | Q2 nhận giá trị 4 | Có | Dùng giá trị sau kiểm tra miền hợp lệ |
| **ITEM_NONRESPONSE** | Người thấy Q2 nhưng không chọn | Có | Giữ missing; áp quy tắc thiếu câu |
| **REFUSED** | Người chọn “không muốn trả lời” | Có, nếu là câu áp dụng | Missing có lý do riêng, không quy thành mức 1 |
| **DONT_KNOW** | Người chọn “không rõ” | Phụ thuộc thiết kế thang | Không tự biến thành 3 “trung lập” |
| **STRUCTURAL_NOT_APPLICABLE** | Câu về ứng dụng bị bỏ qua với người không dùng ứng dụng | Không | **Không** tính như một câu bị bỏ trống do người trả lời |
| **NOT_SHOWN / ROUTING_ERROR** | Câu đáng lẽ hiển thị nhưng giao diện không đưa ra | Có theo thiết kế, nhưng lỗi thu thập | Ghi lỗi biểu mẫu/thiếu nguồn, cần điều tra |
| **PENDING** | Người chưa hoàn tất phiếu | Chưa thể kết luận | Đợi hết hạn cửa sổ hoặc áp chính sách dữ liệu tạm |
| **INVALID_VALUE** | Mã `99` trong trường chỉ nhận 1–5 | Không có điểm hợp lệ | Phân biệt mã sentinel với câu trả lời thật, xử lý theo codebook |

**Nguyên tắc:** xác định **câu nào người đó có nghĩa vụ/khả năng trả lời**, rồi mới đếm **bao nhiêu câu được trả lời**. Nếu câu không áp dụng theo thiết kế, cách tính một thang chỉ số có thể cần **mẫu số riêng** hoặc thậm chí **thang đo khác**; không tự chia cho số câu còn lại rồi giả định mọi phiếu tương đương.

### 5.1. Cần lưu những trường dữ liệu nào?

Trong dữ liệu thực, ngoài `respondent_id` và cột câu trả lời, nên có:

- `questionnaire_version` và `item_id`: xác định bộ câu và nội dung của từng phiên bản.
- `shown_at` / `item_shown`: câu có thật sự được hiển thị không.
- `eligible_for_item`: câu có áp dụng cho người này không theo routing.
- `answer_status`: valid, skipped, refused, don't know, pending, invalid, structural NA.
- `raw_answer` và `scored_value`: lưu cả trước và sau đảo chiều, không sửa dữ liệu gốc.
- `submitted_at`, `completed_at`, `data_as_of`: kiểm tra cửa sổ ghi nhận, dữ liệu đến trễ.
- `survey_weight` hoặc `stratum` nếu khảo sát có thiết kế lấy mẫu/hiệu chỉnh nonresponse.

Trong ví dụ chính, mọi người **đều thuộc tập được hỏi cùng năm câu**, nên **mẫu số tiềm năng mỗi phiếu bằng 5**. Nếu điều kiện này không đúng trong dữ liệu thực, phải sửa hợp đồng chỉ số trước, không sao chép công thức một cách máy móc.

## 6. Các quy tắc tính điểm thường gặp

### 6.1. Quy tắc A — chỉ tính phiếu hoàn chỉnh (*complete-case scoring*)

Chỉ tính điểm nếu người trả lời có **5/5 câu hợp lệ**:

\[
S_i^{\mathrm{complete}}
=
\begin{cases}
\frac{1}{5}\sum_{j=1}^{5} z_{ij}, & n_i=5,\\
\mathrm{NA}, & n_i<5.
\end{cases}
\]

Trong đó `z_{ij}` là điểm đã đảo chiều khi cần và `n_i` là số câu hợp lệ của người `i`.

Với ví dụ, chỉ `R01`, `R05`, `R08` có thể chấm, tức **3/8 phiếu = 37,5%**.

**Ưu điểm:** mọi điểm dựa trên cùng bộ câu; đơn giản, dễ so sánh về mặt cách tính. **Hạn chế:** loại nhiều phiếu nếu chỉ thiếu một câu; nếu những người không hài lòng hay người dùng một thiết bị nào đó thường bỏ câu nhiều hơn, trung bình phiếu hoàn chỉnh **có thể không đại diện** cho toàn bộ người đã gửi phiếu.

### 6.2. Quy tắc B — trung bình mọi câu có trả lời (*available-item mean*)

Nếu `n_i>0`:

\[
S_i^{\mathrm{available}}
=\frac{\sum_{j:z_{ij}\ \text{đã biết}} z_{ij}}{n_i}.
\]

R01 có `22/5=4,4`; R02 có `14/4=3,5`. Nhưng R04 chỉ trả lời ba câu `5,5,5`, cho điểm **5,0** dù đã bỏ hai câu. Nếu người có điểm thấp ở câu khó thường bỏ câu ấy, quy tắc này có thể **làm tăng điểm một cách không mong muốn**.

**Không nên coi chỉ cần trả lời một câu là đủ để tính một chỉ số năm câu**, trừ khi bộ thang đo và mục đích sử dụng cho phép. Việc lấy `mean(..., na.rm=TRUE)` chỉ là thao tác tính toán; nó **không tự kiểm tra độ tin cậy hay tính đại diện của phần đã trả lời**.

### 6.3. Quy tắc C — trung bình có ngưỡng tối thiểu

Đây là **quy tắc chọn cho bài học**:

\[
S_i=
\begin{cases}
\dfrac{\sum_{j:z_{ij}\ \text{đã biết}}z_{ij}}{n_i},
& n_i\ge4,\\
\mathrm{NA}, & n_i<4.
\end{cases}
\]

Sau đó chuyển về thang 0–100:

\[
\text{Score}_{i,0\text{–}100}
=\frac{S_i-1}{5-1}\times100
=25(S_i-1).
\]

Vì câu trả lời hợp lệ 1–5, điểm báo cáo luôn trong **0–100**. Điểm **0** chỉ xuất hiện khi các câu quan sát sau đảo chiều có trung bình **1**, không phải khi thiếu toàn bộ câu.

**Tại sao chọn 4/5?** Đó là thỏa hiệp minh họa giữa mức độ bao phủ và độ đầy đủ bộ câu: chấp nhận thiếu tối đa **một câu**, nhưng không cho điểm khi thiếu từ **hai câu** trở lên. Không có định luật thống kê nào khiến 4/5 trở thành ngưỡng tối ưu mặc định; cần căn cứ bộ thang, nội dung câu và kiểm tra độ nhạy.

### 6.4. Quy tắc D — quy đổi tổng điểm (*prorating*)

Nếu chỉ số gốc được thiết kế là **tổng năm câu**, giá trị có thể dao động từ **5 đến 25**. Với `n_i\ge4` và các câu có trọng số bằng nhau, tổng quy đổi là:

\[
\widehat{T}_{i,\mathrm{prorated}}
=\frac{5}{n_i}\sum_{j:z_{ij}\ \text{đã biết}}z_{ij}
=5S_i.
\]

Ví dụ R02 có tổng quan sát **14** trên bốn câu, nên tổng quy đổi `(5/4)\times14=17,5` điểm. R01 trả lời đủ 5 câu, tổng quy đổi bằng **22**. Hai cách biểu diễn **trung bình 1–5** và **tổng quy đổi 5–25** là phép biến đổi tuyến tính của nhau **trong cùng quy tắc và tập phiếu**.

Tuy nhiên, `17,5` **không phải tổng đã quan sát thật** của năm câu và không nhất thiết là một tổng điểm nguyên. Quy đổi ngầm giả định phần câu bị thiếu có **mức điểm kỳ vọng tương tự phần quan sát**, hoặc bộ thang đo cho phép cách thay thế này. Với các câu đo những nội dung khác nhau, giả định đó có thể không phù hợp.

### 6.5. Quy tắc E — gán điểm cho câu thiếu (*imputation*)

Có thể xem xét điền khuyết trước khi tính điểm, ví dụ bằng mô hình thống kê phù hợp, **multiple imputation** hoặc các quy tắc được chuẩn hóa trong manual. Nhưng:

- **Điền 0** là **ngoài miền Likert 1–5**; không được dùng như câu trả lời thật.
- **Điền 3 (“trung lập”)** là một **giả định mạnh**, không phải phép sửa thiếu dữ liệu trung tính.
- **Điền trung bình của chính người trả lời** cho câu còn trống về thực chất gần với **prorating**, không tạo thêm thông tin độc lập.
- **Điền trung bình toàn bộ nhóm** có thể làm giảm phương sai giả tạo và che dấu khác biệt giữa người.
- **Multiple imputation** cần giả định, biến dự báo thích hợp, nhiều bộ dữ liệu điền khuyết và cách gộp kết quả phản ánh bất định; không đồng nghĩa một bộ dữ liệu được điền một lần rồi coi như quan sát thật.

Nếu phải dùng imputation để ước lượng chỉ số **cấp dân số**, hãy tách rõ **mục tiêu suy luận**, cơ chế thiếu và bước tính điểm. Không nên trộn các điểm điền khuyết với điểm quan sát mà không gắn provenance.

## 7. Tính điểm mẫu theo quy tắc ít nhất 4/5

Áp dụng **đảo chiều Q4**, đếm số câu hợp lệ, tính trung bình trên các câu đã trả lời, rồi đưa về 0–100 **chỉ nếu `n_i\ge4`**:

| Người | Số câu hợp lệ | Trung bình câu đã trả lời (1–5) | Điểm 0–100 theo ngưỡng 4/5 | Trạng thái |
| --- | ---: | ---: | ---: | --- |
| **R01** | 5 | `22/5 = 4,40` | **85,00** | SCORABLE |
| **R02** | 4 | `14/4 = 3,50` | **62,50** | SCORABLE |
| **R03** | 4 | `9/4 = 2,25` | **31,25** | SCORABLE |
| **R04** | 3 | `15/3 = 5,00` | **NA** | INSUFFICIENT_ITEMS |
| **R05** | 5 | `15/5 = 3,00` | **50,00** | SCORABLE |
| **R06** | 0 | **NA** | **NA** | NO_SCORED_ITEMS |
| **R07** | 4 | `14/4 = 3,50` | **62,50** | SCORABLE |
| **R08** | 5 | `8/5 = 1,60` | **15,00** | SCORABLE |

**Quan trọng:** R04 có trung bình phần đã trả lời **5,00**, nhưng **không** có điểm báo cáo theo quy tắc 4/5. Nếu hiển thị con số 5,00 trong bảng chẩn đoán, phải phân biệt nó với **điểm đã đủ điều kiện chấm**. R06 có `0` câu trả lời nên không tính `0/0` hay mặc định điểm 0.

### 7.1. Điểm tổng hợp của nhóm nào?

Có **6 phiếu đủ điều kiện chấm**, gồm `R01, R02, R03, R05, R07, R08`:

\[
\begin{aligned}
\text{Tổng điểm 0–100 của 6 phiếu} &=
85+62{,}5+31{,}25+50+62{,}5+15\\
&=306{,}25,\\
\text{Mean của phiếu đủ điều kiện} &=
\frac{306{,}25}{6}
\approx51{,}04.
\end{aligned}
\]

Nếu muốn diễn giải, hãy nói:

> “Điểm trải nghiệm trung bình **51,04/100 trên 6 phiếu đủ điều kiện chấm**, theo quy tắc cần ít nhất 4/5 câu hợp lệ. Có **2/8 phiếu không đủ dữ liệu để chấm**.”

**Không nói** “điểm trung bình của cả tám người là 51,04” — hai người không đủ điều kiện **chưa có điểm**, nên việc suy rộng ra tám người đòi hỏi giả định hoặc phương pháp xử lý thiếu dữ liệu khác.

### 7.2. Trung vị và độ phân tán cũng cần n

Sáu điểm 0–100 được sắp tăng dần:

`15,00; 31,25; 50,00; 62,50; 62,50; 85,00`.

Trung vị là `(50+62,5)/2 = 56,25`. Trung vị khác mean **51,04**; với sáu người, cả hai ước lượng đều rất nhạy với việc thêm hoặc bỏ một phiếu. Nếu báo nhiều nhóm hoặc thời điểm, cần hiển thị **số phiếu có điểm**, phân phối và tỷ lệ phiếu bị loại, không chỉ một cột điểm.

## 8. So sánh trực tiếp ba lựa chọn chấm điểm

Từ **cùng tám phiếu**, các quy tắc tạo ra dân số tính toán khác nhau:

| Quy tắc | Số phiếu có điểm | Phần trăm trên 8 phiếu | Mean điểm 0–100 của phiếu được chấm | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| **Complete-case 5/5** | 3 | **37,5%** | **50,00** | Chỉ R01, R05, R08 |
| **Ít nhất 4/5 (chọn trong bài)** | 6 | **75,0%** | **51,04** | Thêm R02, R03, R07 |
| **Ít nhất 1/5, không đặt ngưỡng thực chất** | 7 | **87,5%** | **58,04** | Thêm R04 có ba điểm đều bằng 5 |
| **Coi câu thiếu là 0** | Không dùng | Không áp dụng | **Không hợp lệ với thang 1–5** | Tạo điểm ngoài miền và làm lệch nghĩa |

Kiểm tra phép tính hàng thứ ba:

\[
\frac{306{,}25 + 100}{7}
=\frac{406{,}25}{7}
\approx58{,}04.
\]

Chỉ vì **R04** được phép chấm, mean tăng từ khoảng **51,04 lên 58,04 điểm**. Chênh lệch khoảng **6,99 điểm** là do **quy tắc chọn phiếu và cấu trúc missing**, không phải trải nghiệm người dùng bỗng cải thiện.

**Lưu ý:** mức khác biệt 50,00 và 51,04 trong mẫu này **không chứng minh** hai quy tắc tương đương, không thiên lệch hoặc có độ tin cậy giống nhau. Một khảo sát khác có thể cho chênh lệch lớn hơn, nhỏ hơn hoặc trái dấu.

## 9. Chọn ngưỡng tối thiểu như thế nào?

Không nên chọn ngưỡng chỉ để “đạt đủ cỡ mẫu” hoặc làm điểm báo cáo đẹp hơn. Hãy cân bằng bốn yếu tố:

1. **Độ bao phủ:** có bao nhiêu phiếu sẽ có điểm?
2. **Ý nghĩa nội dung:** các câu đã trả lời có đủ đại diện cho cấu trúc muốn đo?
3. **Độ tin cậy và sai lệch:** điểm với 4/5 có tương quan/độ chính xác phù hợp so với điểm đầy đủ không? Mất câu nào đặc biệt quan trọng?
4. **Khả năng so sánh:** hai phiên bản bảng hỏi, hai nhóm người, hai thời kỳ có cùng quy tắc và thành phần câu không?

### 9.1. Mẫu bảng quyết định

| Tình huống | Cách xem xét | Không nên làm |
| --- | --- | --- |
| Thiếu 1 trong 5 câu tương đương nhau về mục tiêu đo | Có thể dùng `mean` các câu còn lại nếu manual/kiểm chứng cho phép | Ngầm coi phần câu thiếu chắc chắn bằng mean |
| Thiếu 2–3 câu, các câu đo nhiều khía cạnh khác nhau | Thường nên ghi không đủ dữ liệu hoặc xử lý theo mô hình đo lường riêng | Chấm dựa trên 1–2 câu như thể đủ 5 |
| Thiếu một câu **trọng yếu** (ví dụ câu an toàn) | Có thể yêu cầu chính câu đó phải có trả lời, dù đã đủ 4/5 | Chỉ đếm số ô và bỏ qua nội dung câu |
| Có câu **không áp dụng do routing hợp lệ** | Sửa định nghĩa thang, phân nhóm eligible hoặc tạo chỉ số riêng | Coi structural NA là từ chối hoặc câu trả lời xấu |
| Bộ thang đã được chuẩn hóa, có manual | Áp đúng tiêu chuẩn chấm điểm của bộ thang | Đổi ngưỡng theo nhu cầu dashboard |
| Dùng điểm để quyết định có hậu quả lớn với cá nhân | Ưu tiên quy tắc nghiêm ngặt, minh bạch, kiểm định và rà soát con người | Tự động suy luận tính cách/năng lực từ vài câu thiếu |

### 9.2. Ngưỡng theo **số câu** hay **tỷ lệ câu**?

Với năm câu đều áp dụng, `n_i\ge4` tương đương **ít nhất 80%** được trả lời. Với một thang 10 câu, “80%” là **8 câu**, chứ không còn là 4 câu.

Nếu thang có **hai tiểu thang** (ví dụ “dễ sử dụng” và “tin tưởng”), quy tắc chung 80% **toàn bộ 10 câu** có thể cho người bỏ hết câu của một tiểu thang mà vẫn đủ điểm tổng. Khi đó cần quy tắc **ngưỡng riêng theo tiểu thang** hoặc chỉ số không được chấm. **Số lượng câu không thay thế được độ bao phủ nội dung**.

### 9.3. Câu trọng yếu và trọng số khác nhau

Khi các câu có trọng số `w_j>0` được xác định **từ trước**, có thể dùng:

\[
S_i^{(w)}
=\frac{\sum_{j\in O_i}w_j z_{ij}}
{\sum_{j\in O_i}w_j},
\]

với `O_i` là tập câu có điểm hợp lệ. Nhưng trọng số làm thay đổi ý nghĩa chỉ số và **không tự xử lý missingness**. Có thể cần quy tắc phụ: **ít nhất bốn câu, trong đó Q4 bắt buộc**, hoặc đạt tỷ lệ **trọng số được quan sát** tối thiểu. Nếu Q4 bắt buộc và bị thiếu, phải ghi **INCOMPLETE_REQUIRED_ITEM**, không cố suy điểm bằng câu còn lại.

Trong ví dụ chính, **năm câu cùng trọng số**, không có điều kiện câu bắt buộc riêng. Vì vậy mọi kết quả chuẩn trong bài dùng **ngưỡng 4/5**, không tự trộn thêm quy tắc trọng yếu khi tính.

## 10. Missingness không ngẫu nhiên và nguy cơ sai lệch

Thiếu câu có thể liên quan trực tiếp tới trải nghiệm:

- Người bực bội có thể bỏ qua câu đòi hỏi nhớ lại chi tiết.
- Người không nhận được phản hồi có thể từ chối câu về tốc độ phản hồi.
- Giao diện trên thiết bị nhỏ có thể làm một số câu ít được nhìn thấy.
- Người mới có thể ít hiểu thuật ngữ hơn người dùng lâu năm.
- Một phiên bản câu hỏi có thể gây khó hiểu hơn phiên bản trước.

Vì thế, việc chỉ tính trung bình các câu có sẵn **không tự bảo đảm** rằng giá trị thiếu giống với câu đã trả lời.

### 10.1. MCAR, MAR và MNAR

| Cơ chế thiếu | Mô tả trực giác | Ví dụ có thể xảy ra | Hàm ý |
| --- | --- | --- | --- |
| **MCAR** (*Missing Completely At Random*) | Việc thiếu không phụ thuộc dữ liệu quan sát hay chưa quan sát, theo giả định | Một lỗi ngẫu nhiên độc lập khiến một ô không được lưu | Complete-case có thể không thiên lệch cho nhiều mục tiêu dưới điều kiện phù hợp nhưng giảm hiệu quả |
| **MAR** (*Missing At Random*) | Sau khi điều kiện hóa trên biến quan sát phù hợp, việc thiếu không còn phụ thuộc giá trị còn thiếu | Thiếu Q3 liên quan thiết bị/kênh đã ghi nhận | Có thể dùng mô hình, trọng số hoặc imputation nếu biến giải thích missing và mô hình đủ phù hợp |
| **MNAR** (*Missing Not At Random*) | Ngay cả sau khi điều kiện hóa trên dữ liệu quan sát, việc thiếu vẫn phụ thuộc giá trị chưa được quan sát | Người cực kỳ không hài lòng có xu hướng bỏ câu về mức hài lòng của họ | Cần giả định bổ sung và **phân tích độ nhạy**, không thể “sửa” chắc chắn từ dữ liệu quan sát đơn thuần |

Các cơ chế này là **giả định về quá trình sinh dữ liệu**, không phải nhãn có thể xác định chắc chắn chỉ bằng cách nhìn một bảng số. Dữ liệu quan sát có thể cung cấp dấu hiệu như tỷ lệ bỏ câu theo thiết bị, kênh hay điểm những câu khác, nhưng **không thể kiểm chứng đầy đủ MAR so với MNAR chỉ từ các giá trị đã thấy**.

### 10.2. Hai tầng thiếu dữ liệu phải xử lý riêng

1. **Item nonresponse:** người đã có một bản ghi khảo sát nhưng bỏ một số câu. Quy tắc 4/5 trong bài xử lý **khả năng chấm điểm của bản ghi này**.
2. **Unit nonresponse:** người được mời nhưng không trả lời khảo sát nào. Những người này **không có dòng** trong bảng tám phiếu hoặc có trạng thái riêng ở bảng mời tham gia.

Một chỉ số trung bình trên phiếu có thể chấm **không tự đại diện** cho tất cả người đã được mời. Nếu mục tiêu là trải nghiệm của toàn bộ người dùng sản phẩm, phải xem thêm **cách mời, khung chọn, tỷ lệ phản hồi, nonresponse và trọng số khảo sát**.

## 11. Chẩn đoán độ thiếu theo từng câu và từng người

Với dữ liệu 8 phiếu:

| Câu | Số có điểm | Số thiếu | Tỷ lệ thiếu trên 8 người |
| --- | ---: | ---: | ---: |
| Q1 | 7 | **1** | **12,5%** |
| Q2 | 5 | **3** | **37,5%** |
| Q3 | 5 | **3** | **37,5%** |
| Q4 | 7 | **1** | **12,5%** |
| Q5 | 6 | **2** | **25,0%** |
| **Tổng ô** | **30** | **10** | **25,0% trên 40 ô** |

Q2 và Q3 có tỷ lệ bỏ trống **cao hơn** Q1 và Q4 trong dữ liệu minh họa. Đây là **dấu hiệu để kiểm tra wording, điều kiện hiển thị và mức độ khó trả lời**; với chỉ tám phiếu, chưa thể kết luận sự khác biệt là ổn định về mặt thống kê.

### 11.1. Mẫu hình bỏ câu cũng quan trọng

R04 bỏ **đúng hai câu Q2 và Q3** nhưng có điểm 5 ở ba câu còn lại sau đảo chiều. Không biết R04 sẽ chọn gì ở Q2/Q3. Việc tính “available mean = 5” **không chứng minh** trải nghiệm của R04 ở cả năm khía cạnh ở mức tối đa.

R06 bỏ **cả năm câu**. Điều này khác R02/R03/R07 — mỗi người thiếu đúng **một câu**. Một chỉ số tốt nên giữ riêng **`n_answered`** hoặc **`coverage_ratio`**, không chỉ giữ điểm cuối cùng.

### 11.2. Kiểm tra theo phân khúc và phiên bản biểu mẫu

Trong dữ liệu thật, có thể tính:

- `missing_rate_by_item` theo thiết bị, nguồn traffic, thị trường, ngôn ngữ.
- `scorable_rate` theo thời điểm, phiên bản bảng hỏi, nhóm A/B.
- Tỷ lệ bỏ câu có tính lặp lại theo vị trí câu trong bảng hỏi.
- Phân phối các câu đã trả lời của nhóm **đủ 5/5**, **chỉ 4/5**, **dưới 4/5**.
- Tỷ lệ **câu không hiển thị** do routing so với **câu đã hiển thị nhưng bỏ qua**.

**Không nên so sánh điểm hai nhóm** trước khi xem nhóm nào có nhiều phiếu chưa được chấm hơn. Ngay cả khi chỉ số của mỗi nhóm cùng nằm trong 0–100, **tập người có điểm có thể khác nhau** do thiếu dữ liệu.

## 12. Phân tích độ nhạy: câu trả lời thiếu có thể làm thay đổi kết luận đến đâu?

Một cách minh họa rủi ro là đặt **giới hạn cực trị**, giả sử mỗi câu còn thiếu (và thực sự thuộc cùng thang 1–5) có thể nhận **bất kỳ giá trị từ 1 tới 5** sau đảo chiều. Khi đó ta tính **điểm toàn bộ năm câu** của mỗi người nếu câu thiếu đều bằng mức thấp nhất hoặc cao nhất.

Đây **không phải** cách chọn điểm chính thức; nó là **phân tích biên độ dựa trên miền giá trị**, giúp thấy thiếu dữ liệu còn để ngỏ bao nhiêu khả năng.

Với tổng điểm quan sát `A_i` trên `n_i` câu, số câu thiếu `m_i=5-n_i`:

\[
\begin{aligned}
S_{i,\min} &= \frac{A_i + m_i\times 1}{5},\\
S_{i,\max} &= \frac{A_i + m_i\times 5}{5},\\
\text{Score}_{i,\min/\max} &=25(S_{i,\min/\max}-1).
\end{aligned}
\]

Với người không trả lời câu nào, ta đặt `A_i=0` **chỉ làm tổng số điểm đã quan sát trong công thức biên**, không có nghĩa câu trả lời thật bằng 0.

| Phiếu | Số câu thiếu | Điểm thấp nhất nếu biết đủ 5 câu | Điểm cao nhất nếu biết đủ 5 câu |
| --- | ---: | ---: | ---: |
| R01 | 0 | 85 | 85 |
| R02 | 1 | 50 | 70 |
| R03 | 1 | 25 | 45 |
| R04 | 2 | 60 | 100 |
| R05 | 0 | 50 | 50 |
| R06 | 5 | 0 | 100 |
| R07 | 1 | 50 | 70 |
| R08 | 0 | 15 | 15 |
| **Mean cả tám phiếu (giả định đã biết toàn bộ)** | | **41,875** | **66,875** |

Tính kiểm tra:

\[
\frac{85+50+25+60+50+0+50+15}{8}
=41{,}875,
\]

\[
\frac{85+70+45+100+50+100+70+15}{8}
=66{,}875.
\]

**Diễn giải đúng:** nếu cả tám người thực sự đủ điều kiện trả lời năm câu và mỗi câu thiếu có giá trị tiềm ẩn nằm trong 1–5, **mean điểm hoàn chỉnh của tám phiếu này** nằm trong khoảng **41,875–66,875**. Đây là **khoảng giới hạn logic do dữ liệu chưa biết**, **không phải khoảng tin cậy 95%**, không gộp bất định lấy mẫu, không sửa lỗi khung khảo sát và không cho phép suy rộng tới người chưa trả lời khảo sát.

### 12.1. Phân tích độ nhạy theo ngưỡng

Nên báo song song:

- **Complete-case 5/5:** 3 người có điểm, mean **50,00**.
- **Ngưỡng 4/5:** 6 người có điểm, mean **51,04**.
- **Ngưỡng ít nhất 1/5:** 7 người có điểm, mean **58,04**.

Những mean này tính trên **tập người khác nhau**. Không nên dùng chênh lệch như “hiệu ứng của việc tăng ngưỡng” với nghĩa nhân quả; đây là **độ nhạy của một KPI đối với quy tắc chấm điểm**.

### 12.2. Độ nhạy theo vị trí câu thiếu

Nếu một câu đo **khía cạnh đặc thù** (ví dụ “tốc độ phản hồi”), bỏ chính câu đó có thể làm chỉ số mất một phần nội dung. Vì thế chỉ quan sát tỷ lệ thiếu **1/5** chưa đủ. Cần kiểm tra **câu nào bị thiếu**, đặc biệt với thang đo đa chiều hoặc có đảo chiều.

## 13. Cách quyết định quy tắc trước khi xem kết quả

Một quy trình có thể kiểm toán:

~~~mermaid
flowchart TD
  A["Chốt mục tiêu của thang đo và manual nếu có"] --> B["Xác định câu được hỏi / không áp dụng / thiếu"]
  B --> C["Kiểm tra miền Likert và đảo chiều câu nghịch"]
  C --> D{"Có yêu cầu câu cốt lõi bắt buộc?"}
  D -->|Có| E["Kiểm tra câu bắt buộc trước"]
  D -->|Không| F["Đếm số câu hợp lệ"]
  E --> F
  F --> G{"Đạt ngưỡng tối thiểu?"}
  G -->|Không| H["Giữ NA, gắn lý do, báo tỷ lệ không chấm"]
  G -->|Có| I["Trung bình các câu hợp lệ"]
  I --> J["Chuẩn hóa 0–100 hoặc quy đổi tổng theo manual"]
  H --> K["Đối soát phiếu, câu thiếu và các nhóm"]
  J --> K
  K --> L["Phân tích độ nhạy, công bố quy tắc và giới hạn"]
~~~

**Nên chốt quy tắc trước khi xem kết quả khảo sát**, nhất là khi so sánh hai phiên bản sản phẩm, nhóm A/B hoặc KPI theo tháng. Nếu chọn ngưỡng sau khi thử nhiều phương án chỉ để có kết luận mong muốn, báo cáo có nguy cơ **cherry-picking**.

Khi buộc phải thay đổi quy tắc sau một đợt thu thập, hãy ghi **phiên bản metric**, lý do, ngày hiệu lực, chạy lại các kỳ so sánh được và trình bày chênh lệch giữa quy tắc cũ–mới.

## 14. Python/pandas: ví dụ chấm điểm tự chứa

Đoạn mã sau có thể chạy khi môi trường Python đã cài **pandas** và **NumPy**. Mọi dữ liệu được định nghĩa ngay trong mã, không đọc file hoặc gọi dịch vụ ngoài. Nó **giữ nguyên toàn bộ tám phiếu**, bao gồm R06; tạo điểm riêng và trạng thái, thay vì xóa dòng không đủ dữ liệu.

~~~python
import numpy as np
import pandas as pd

# 1. Dữ liệu thô: None = câu đã được hỏi nhưng chưa có trả lời hợp lệ.
responses = pd.DataFrame(
    [
        ("R01", 5,    4,    4,    2,    5),
        ("R02", 4,    3, None,    3,    4),
        ("R03", 2, None,    3,    4,    2),
        ("R04", 5, None, None,    1,    5),
        ("R05", 3,    3,    3,    3,    3),
        ("R06", None, None, None, None, None),
        ("R07", 4,    4,    5,    5, None),
        ("R08", 1,    2,    2,    4,    1),
    ],
    columns=["respondent_id", "q1", "q2", "q3", "q4_raw", "q5"],
)

raw_items = ["q1", "q2", "q3", "q4_raw", "q5"]

# 2. Kiểm tra đơn vị quan sát và miền trả lời hợp lệ 1..5.
assert len(responses) == 8
assert responses["respondent_id"].is_unique
assert responses["respondent_id"].notna().all()
assert responses[raw_items].stack().isin([1, 2, 3, 4, 5]).all()

# 3. Đảo chiều câu phủ định Q4; giá trị thiếu vẫn là thiếu.
responses["q4_scored"] = 6 - responses["q4_raw"]
score_items = ["q1", "q2", "q3", "q4_scored", "q5"]

# 4. Tạo chỉ số đủ dữ liệu và trung bình chỉ trên câu đã trả lời.
responses["n_answered"] = responses[score_items].notna().sum(axis=1)
responses["n_missing"] = 5 - responses["n_answered"]
responses["coverage_ratio"] = responses["n_answered"] / 5
responses["observed_sum"] = responses[score_items].sum(
    axis=1, min_count=1
)
responses["available_mean"] = responses[score_items].mean(axis=1)

# 5. Quy tắc được chọn: ít nhất 4/5 câu có điểm hợp lệ.
MIN_ANSWERED = 4
responses["scorable"] = responses["n_answered"].ge(MIN_ANSWERED)
responses["score_mean_1_5"] = responses["available_mean"].where(
    responses["scorable"]
)
responses["score_0_100"] = (
    (responses["score_mean_1_5"] - 1) * 25
)

# Tổng quy đổi 5..25 cho các phiếu đủ điều kiện chấm.
responses["prorated_total_5_25"] = (
    responses["observed_sum"] * 5
    / responses["n_answered"].replace(0, np.nan)
).where(responses["scorable"])

# 6. Trạng thái cần giữ riêng để kiểm toán.
responses["score_status"] = "SCORABLE"
responses.loc[
    responses["n_answered"].between(1, 3),
    "score_status"
] = "INSUFFICIENT_ITEMS"
responses.loc[
    responses["n_answered"].eq(0),
    "score_status"
] = "NO_SCORED_ITEMS"

# 7. Một biến so sánh: complete-case 5/5.
responses["complete_only_score_0_100"] = (
    ((responses["available_mean"] - 1) * 25)
    .where(responses["n_answered"].eq(5))
)

assert responses["n_answered"].tolist() == [5, 4, 4, 3, 5, 0, 4, 5]
assert responses["n_missing"].sum() == 10
assert int(responses["scorable"].sum()) == 6
assert int(responses["score_0_100"].notna().sum()) == 6
assert int(responses["complete_only_score_0_100"].notna().sum()) == 3

expected = {
    "R01": 85.00, "R02": 62.50, "R03": 31.25,
    "R05": 50.00, "R07": 62.50, "R08": 15.00,
}
actual = (
    responses.set_index("respondent_id")
    ["score_0_100"].dropna().to_dict()
)
assert set(actual) == set(expected)
for rid, value in expected.items():
    assert np.isclose(actual[rid], value)

assert responses.loc[
    responses["respondent_id"].eq("R04"), "score_0_100"
].isna().all()
assert responses.loc[
    responses["respondent_id"].eq("R06"), "score_0_100"
].isna().all()
assert np.isclose(responses["score_0_100"].mean(), 51.0416666667)
assert np.isclose(
    responses["complete_only_score_0_100"].mean(), 50.0
)

# 8. Tính tỷ lệ đủ điều kiện chấm, độ thiếu theo từng câu.
scorable_rate = responses["scorable"].mean()
item_missing = responses[raw_items].isna().sum()
item_missing_rate = item_missing / len(responses)
assert np.isclose(scorable_rate, 0.75)
assert item_missing.to_dict() == {
    "q1": 1, "q2": 3, "q3": 3, "q4_raw": 1, "q5": 2
}

print("KẾT QUẢ CHẤM")
print(responses[[
    "respondent_id", "n_answered", "score_status",
    "score_mean_1_5", "score_0_100", "prorated_total_5_25"
]].to_string(index=False))
print("\nSố câu thiếu theo item:\n", item_missing.to_string())
print("\nTỷ lệ thiếu theo item:\n", item_missing_rate.to_string())
print("\nTỷ lệ phiếu có thể chấm:", scorable_rate)
print("Mean điểm 0-100 của phiếu có thể chấm:",
      responses["score_0_100"].mean())
~~~

### 14.1. Vì sao phải giữ `respondent_id` sau chấm?

Nếu chỉ trả ra một cột trung bình, rất khó truy vết người có điểm cao vì chỉ trả lời một câu. Việc giữ `respondent_id`, `n_answered`, `score_status` và mã câu gốc giúp:

- Đối soát một dòng mỗi người, không nhân bản bởi bảng chi tiết câu trả lời.
- Phát hiện chênh lệch giữa điểm thô và điểm sau đảo Q4.
- Xác định phiếu nào bị loại theo ngưỡng, thay vì âm thầm xóa chúng khỏi kết quả.
- Theo dõi độ thiếu theo phiên bản biểu mẫu, phân khúc và kỳ báo cáo.

**Không dùng những ID khảo sát thật trong báo cáo công khai nếu không cần thiết.** Khóa định danh phục vụ kiểm toán cần được kiểm soát quyền truy cập; bảng tổng hợp cho người ra quyết định có thể chỉ cần nhóm, số lượng và điểm số.

### 14.2. Tại sao `mean(axis=1)` cần đi kèm `n_answered`?

Trong pandas, phép trung bình bỏ qua giá trị thiếu theo hành vi mặc định phù hợp của DataFrame. Vậy `available_mean` của R04 vẫn bằng **5,0** dù chỉ có **3/5 câu**. Công thức này chưa “sai”, nhưng việc sử dụng nó làm KPI sẽ **khác quy tắc đã chốt**.

Đoạn mã không xóa `available_mean` vì nó hữu ích để kiểm tra, song chỉ tạo **`score_mean_1_5` có giá trị khi `n_answered>=4`**. Một phiếu thiếu toàn bộ trả `NaN` chứ không tính chia cho 0.

### 14.3. Kiểm tra ngưỡng và cách đảo câu

Một lỗi nghiêm trọng là quên đảo Q4. Với R07, Q4 thô bằng **5**, nhưng **Q4_scored = 1**. Nếu không đảo, bốn câu đã có của R07 sẽ là `4,4,5,5`, mean **4,5** → **87,5/100**, thay vì `4,4,5,1`, mean **3,5** → **62,5/100**. Sai **25 điểm** chỉ vì quên chiều của một câu.

Nếu phiên bản bảng hỏi đổi câu phủ định thành câu thuận, không được tiếp tục chạy `6 - Q4` cho bản mới. Phải lưu **questionnaire_version** và quy tắc mã hóa từng câu tương ứng.

## 15. R: chấm cùng dữ liệu bằng `rowMeans()` và `rowSums()`

Ví dụ R sau **không cần gói ngoài base R**. Điểm trả về phải khớp cách tính pandas ở mục 14. Các giá trị thiếu dùng `NA_real_` để phân biệt với điểm 0.

~~~r
responses <- data.frame(
  respondent_id = sprintf("R%02d", 1:8),
  q1 = c(5, 4, 2, 5, 3, NA, 4, 1),
  q2 = c(4, 3, NA, NA, 3, NA, 4, 2),
  q3 = c(4, NA, 3, NA, 3, NA, 5, 2),
  q4_raw = c(2, 3, 4, 1, 3, NA, 5, 4),
  q5 = c(5, 4, 2, 5, 3, NA, NA, 1)
)

stopifnot(
  nrow(responses) == 8L,
  !anyDuplicated(responses$respondent_id)
)

# Câu phủ định: đảo 1 <-> 5, 2 <-> 4, giữ 3; NA vẫn là NA.
responses$q4_scored <- 6 - responses$q4_raw
items <- c("q1", "q2", "q3", "q4_scored", "q5")
scored <- responses[, items, drop = FALSE]

valid_values <- unlist(scored, use.names = FALSE)
valid_values <- valid_values[!is.na(valid_values)]
stopifnot(all(valid_values %in% 1:5))

responses$n_answered <- rowSums(!is.na(scored))
responses$n_missing <- 5L - responses$n_answered
responses$available_mean <- rowMeans(scored, na.rm = TRUE)

# rowMeans(all NA, na.rm=TRUE) trả NaN; báo thiếu, không tạo điểm 0.
responses$available_mean[responses$n_answered == 0L] <- NA_real_

responses$scorable <- responses$n_answered >= 4L
responses$score_0_100 <- ifelse(
  responses$scorable,
  (responses$available_mean - 1) * 25,
  NA_real_
)
responses$complete_only_score <- ifelse(
  responses$n_answered == 5L,
  (responses$available_mean - 1) * 25,
  NA_real_
)

responses$score_status <- ifelse(
  responses$n_answered == 0L, "NO_SCORED_ITEMS",
  ifelse(responses$scorable, "SCORABLE", "INSUFFICIENT_ITEMS")
)

expected <- c(85, 62.5, 31.25, NA, 50, NA, 62.5, 15)
stopifnot(
  identical(as.integer(responses$n_answered),
            c(5L, 4L, 4L, 3L, 5L, 0L, 4L, 5L)),
  isTRUE(all.equal(responses$score_0_100, expected)),
  sum(!is.na(responses$score_0_100)) == 6L,
  sum(!is.na(responses$complete_only_score)) == 3L,
  isTRUE(all.equal(mean(responses$score_0_100, na.rm = TRUE),
                   51.0416666666667)),
  isTRUE(all.equal(mean(responses$complete_only_score, na.rm = TRUE),
                   50))
)

print(responses[, c(
  "respondent_id", "n_answered", "score_status",
  "available_mean", "score_0_100"
)])

raw_items <- c("q1", "q2", "q3", "q4_raw", "q5")
item_missing <- colSums(is.na(responses[, raw_items]))
stopifnot(
  identical(as.integer(item_missing), c(1L, 3L, 3L, 1L, 2L))
)
print(item_missing)
~~~

**Lưu ý kỹ thuật của R:** `rowMeans(..., na.rm=TRUE)` tính trên các ô có điểm; với một hàng toàn `NA` nó có thể tạo `NaN`. Ví dụ chuyển trường hợp ấy về `NA_real_` và áp **ngưỡng chấm** riêng. Nếu viết `rowSums(..., na.rm=TRUE)` trên toàn hàng thiếu, tổng có thể bằng **0**, nhưng đó chỉ là tổng số học của **tập không có giá trị**, không phải bằng chứng người đó có trải nghiệm 0.

Trong một hệ thống thật, hãy dùng metadata `shown/eligible/reason` và phiên bản thang đo; không thể suy nguyên nhân thiếu từ ký hiệu `NA` đơn thuần.

## 16. SQL: đưa bảng câu trả lời về đúng grain người và giữ phiếu không chấm

Nếu dữ liệu nằm trong cơ sở dữ liệu, có thể triển khai tương đương bằng SQL. Ví dụ dưới đây dùng **PostgreSQL** với `VALUES`, nên chạy độc lập với dữ liệu minh họa:

~~~sql
WITH responses(respondent_id, q1, q2, q3, q4_raw, q5) AS (
  VALUES
    ('R01', 5, 4, 4, 2, 5),
    ('R02', 4, 3, NULL::integer, 3, 4),
    ('R03', 2, NULL::integer, 3, 4, 2),
    ('R04', 5, NULL::integer, NULL::integer, 1, 5),
    ('R05', 3, 3, 3, 3, 3),
    ('R06', NULL::integer, NULL::integer, NULL::integer,
            NULL::integer, NULL::integer),
    ('R07', 4, 4, 5, 5, NULL::integer),
    ('R08', 1, 2, 2, 4, 1)
),
item_grain AS (
  -- Đưa về grain một người x một câu; giữ cả giá trị NULL.
  SELECT
    r.respondent_id,
    item.item_code,
    item.scored_value
  FROM responses AS r
  CROSS JOIN LATERAL (
    VALUES
      ('Q1', r.q1),
      ('Q2', r.q2),
      ('Q3', r.q3),
      ('Q4', 6 - r.q4_raw),
      ('Q5', r.q5)
  ) AS item(item_code, scored_value)
),
by_respondent AS (
  SELECT
    respondent_id,
    COUNT(scored_value) AS n_answered,
    AVG(scored_value::numeric) AS available_mean
  FROM item_grain
  GROUP BY respondent_id
)
SELECT
  respondent_id,
  n_answered,
  CASE
    WHEN n_answered = 0 THEN 'NO_SCORED_ITEMS'
    WHEN n_answered < 4 THEN 'INSUFFICIENT_ITEMS'
    ELSE 'SCORABLE'
  END AS score_status,
  ROUND(available_mean, 4) AS available_mean,
  CASE WHEN n_answered >= 4
    THEN ROUND(25 * (available_mean - 1), 2)
    ELSE NULL
  END AS score_0_100
FROM by_respondent
ORDER BY respondent_id;
~~~

**Điểm mấu chốt:**

- `COUNT(scored_value)` **không đếm NULL** nên chính xác là số câu có điểm; `COUNT(*)` trong `item_grain` sẽ luôn bằng 5 cho mỗi người, **không phải số đã trả lời**.
- `AVG(scored_value)` trong SQL bỏ `NULL`; nhóm toàn NULL nhận `NULL`, cần giữ nguyên.
- `CROSS JOIN LATERAL (VALUES...)` tạo **năm dòng mỗi người**, kể cả người không có điểm; bước `GROUP BY respondent_id` mới đưa về **một dòng mỗi phiếu**.
- `6 - NULL` trong SQL trả `NULL`, giữ nguyên việc thiếu câu phủ định.
- Kết quả cuối vẫn **8 dòng**, hai phiếu không chấm là `R04` và `R06`.

Nếu nguồn thực có bảng câu trả lời theo `(respondent_id,item_id)`, trước hết phải kiểm tra khóa đó có duy nhất không. Một người có thể lưu **nhiều lần chỉnh sửa câu trả lời**, cần quy tắc chọn phiên bản hợp lệ cuối cùng trước khi đếm câu; không dùng `SUM` hoặc `AVG` của các bản nháp như thể đó là các câu hỏi khác nhau.

## 17. Trọng số khảo sát và quy tắc chấm là hai lớp khác nhau

Có hai loại “trọng số” thường bị đánh đồng:

1. **Trọng số câu hỏi (`item weight`):** quyết định câu nào đóng góp bao nhiêu vào **điểm của một người**. Ví dụ chính dùng **5 câu bằng nhau**.
2. **Trọng số người trả lời (`survey weight`):** quyết định mỗi người trong mẫu đại diện cho bao nhiêu người trong **tổng thể mục tiêu** theo thiết kế lấy mẫu/điều chỉnh không phản hồi.

Nếu `s_i` là **điểm của người đủ điều kiện chấm** và `w_i` là trọng số khảo sát phù hợp, một cách tính **trung bình có trọng số trong tập người được chấm** là:

\[
\bar s_{w,\mathrm{scorable}}
=\frac{\sum_{i\in C}w_i s_i}{\sum_{i\in C}w_i},
\]

trong đó `C` là tập phiếu đủ điều kiện. Công thức này **không tự chữa được** việc những người thiếu nhiều câu bị loại khỏi tập `C`, và cũng không mặc nhiên là ước lượng không thiên lệch cho tổng thể. Muốn suy rộng đến tất cả người được mời hay toàn bộ người dùng, cần xét thêm **xác suất chọn, thiếu đơn vị khảo sát, thiếu câu hỏi và hiệu chỉnh trọng số có cơ sở**.

### 17.1. Không dùng trọng số điểm để che việc bỏ câu trọng yếu

Ví dụ nếu Q4 được đánh trọng số lớn vì liên quan khó khăn trong liên hệ, một người bỏ Q4 sẽ thiếu phần thông tin đáng kể. Chia tổng điểm có trọng số cho **tổng trọng số các câu quan sát** có thể cho ra một điểm nhìn rất chắc chắn, nhưng lại **không đo được khía cạnh trọng yếu**. Khi ấy tốt hơn nên có **điều kiện bắt buộc** hoặc báo không đủ dữ liệu, tùy thiết kế đo lường.

### 17.2. Kích thước mẫu và độ bất định

Với **6 phiếu có thể chấm** trong ví dụ, mean 51,04 là mô tả của sáu phiếu này. Nó **không đi kèm khoảng tin cậy hợp lệ** nếu chưa xác định cách lấy mẫu, mức độc lập của quan sát và cơ chế thiếu. Việc tính `sd(score)/sqrt(6)` không tự xử lý nonresponse, phân tầng hoặc cụm lấy mẫu. Nếu người dùng được mời theo hộ gia đình, tòa nhà hay thị trường, sai số chuẩn cần phù hợp **thiết kế và cấu trúc phụ thuộc**.

## 18. Khi nào cần xử lý thiếu bằng mô hình?

Quy tắc **4/5 + available mean** thích hợp để minh họa chỉ số tác nghiệp khi:

- Cùng một bộ năm câu thực sự áp dụng với mọi phiếu.
- Các câu thuộc cùng cấu trúc đo và việc dùng trung bình có cơ sở.
- Thiếu tối đa một câu là mức được chấp nhận theo định nghĩa chỉ số.
- Có theo dõi missingness để không che tỷ lệ phiếu bị loại.

Nhưng nếu mục tiêu là **ước lượng trung bình trải nghiệm của toàn bộ người đã được mời**, hoặc thiếu câu có liên quan đến kết quả, một quy tắc điểm tác nghiệp **không đủ**. Cần kế hoạch phân tích phù hợp.

### 18.1. Những lựa chọn nâng cao

| Phương án | Khi nào đáng cân nhắc | Giới hạn |
| --- | --- | --- |
| **Multiple imputation** | Có các biến liên quan đến thiếu và kết quả, giả định MAR được biện hộ, cần suy luận với bất định | Không tự sửa MNAR; phải gộp nhiều bộ phân tích đúng cách |
| **Inverse probability weighting** | Có mô hình xác suất một phiếu đủ điều kiện chấm, và điều kiện nhận dạng phù hợp | Trọng số có thể rất lớn; khó xử lý missing phụ thuộc giá trị chưa quan sát |
| **Mô hình đo lường/latent trait** | Có bộ câu đủ lớn, giả định mô hình và dữ liệu thẩm định | Phức tạp, cần kiểm định tính bất biến đo lường và khả năng nhận dạng |
| **Pattern-mixture / sensitivity** | Cần đánh giá kịch bản thiếu **MNAR** | Kết quả phụ thuộc giả định độ lệch không quan sát |
| **Giới hạn thấp–cao theo miền điểm** | Muốn minh bạch phần chưa biết ngay với mẫu nhỏ | Có thể rất rộng, **không phải** khoảng tin cậy |
| **Thu thập lại có kiểm soát** | Sai sót do giao diện/routing và có thể sửa ngay | Có thể sinh thiên lệch nếu chỉ một nhóm được nhắc lại |

**Không đưa một phương pháp phức tạp vào chỉ để tăng số câu có vẻ đầy đủ.** Chọn phương pháp phụ thuộc **estimand** (đại lượng muốn ước lượng), thiết kế khảo sát, cơ chế thiếu khả dĩ, dữ liệu phụ trợ, mức bất định chấp nhận được và hệ quả của quyết định.

## 19. Báo cáo điểm có thể tái lập và kiểm toán

Một báo cáo điểm khảo sát nên có **hai lớp bảng**.

### 19.1. Lớp chi tiết dành cho kiểm tra chất lượng

| Trường | Ý nghĩa |
| --- | --- |
| `respondent_id` | Khóa phiếu đã ẩn danh/pseudonym phù hợp |
| `questionnaire_version` | Phiên bản wording, hướng đảo và cấu trúc thang |
| `n_eligible_items` | Số câu thực sự áp dụng cho người đó |
| `n_answered` | Số câu có điểm hợp lệ |
| `n_missing_by_reason` | Thiếu do skipped, refused, not shown, routing, pending... |
| `reverse_coding_applied` | Có dùng đúng rule cho câu phủ định không |
| `score_status` | SCORABLE / INSUFFICIENT / NO_SCORED_ITEMS / NOT_APPLICABLE... |
| `score_0_100` | Chỉ có giá trị khi đạt hợp đồng chỉ số |
| `metric_version` | Quy tắc ngưỡng và quy đổi được áp dụng |
| `data_as_of` | Mốc chốt dữ liệu và cửa sổ hoàn thiện phiếu |

### 19.2. Lớp tổng hợp dành cho quản lý

Với ví dụ:

| Chỉ số | Kết quả | Phạm vi |
| --- | ---: | --- |
| Phiếu có trong tập ví dụ | **8** | Không phải số lời mời |
| Câu hợp lệ / tổng câu cần hỏi | **30/40 = 75%** | Độ đầy đủ theo ô |
| Phiếu chấm được ≥4/5 | **6/8 = 75%** | Độ phủ chấm điểm |
| Phiếu đầy đủ 5/5 | **3/8 = 37,5%** | Complete-case |
| Phiếu chưa chấm do thiếu từ hai câu | **2/8 = 25%** | R04, R06 |
| Mean điểm của phiếu chấm được | **51,04/100** | **6 phiếu**, không phải cả tám |
| Median điểm của phiếu chấm được | **56,25/100** | **6 phiếu** |
| Mean điểm complete-case | **50,00/100** | **3 phiếu**, để so độ nhạy |

**Mẫu diễn giải dành cho người ra quyết định:**

> “Trong **8 phiếu khảo sát giả định** của kỳ, **6 phiếu đạt ngưỡng ít nhất 4/5 câu hợp lệ** để tính điểm trải nghiệm. Mean của **6 phiếu có thể chấm** là **51,04/100** và trung vị là **56,25/100**. Hai phiếu còn lại chưa được chấm vì chỉ trả lời 3/5 hoặc 0/5 câu; kết quả không thể tự suy rộng thành điểm của toàn bộ người được mời. Quy tắc tính điểm, câu đảo chiều và tỷ lệ thiếu theo câu cần được giữ cố định khi so sánh các kỳ.”

## 20. Các lỗi phổ biến và cách khắc phục

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| `fillna(0)` cho Likert 1–5 | Tạo mức điểm không hợp lệ; kéo điểm sai | Giữ NA, chấm theo ngưỡng hoặc phương án missing được duyệt |
| `fillna(3)` vì 3 là trung lập | Bịa câu trả lời “trung lập”, giảm độ phân tán | Chỉ điền khuyết nếu mô hình/giả định có cơ sở |
| Quên đảo chiều Q4 | Người gặp khó khăn nhiều bị ghi thành điểm cao | Lưu codebook chiều câu và kiểm tra `6-Q4_raw` |
| Tính `mean(skipna)` khi chỉ trả lời 1 câu | Điểm không đủ nội dung đo | Đặt ngưỡng và/hoặc câu bắt buộc |
| Xóa R04/R06 khỏi bảng gốc | Mất bằng chứng thiếu câu, không kiểm toán tỷ lệ loại | Giữ hàng và trạng thái, tách tập chấm để tổng hợp |
| Chấm cả phiếu có 0 câu như 0 điểm | Nhầm thiếu dữ liệu với trải nghiệm cực tệ | `score = NA`, trạng thái `NO_SCORED_ITEMS` |
| Coi câu không áp dụng do routing là bỏ trống | Giảm giả độ bao phủ | Gắn lý do structural NA và sửa mẫu số/cấu trúc thang |
| Coi “không biết” là mức 3 | Trộn không có ý kiến với trung lập | Giữ danh mục trả lời riêng, mapping theo manual |
| Chia tổng điểm quan sát cho 5 dù thiếu một câu | Vô tình phạt điểm cho câu thiếu | Nếu dùng available mean, chia **số câu quan sát** và ghi quy tắc |
| Đổi ngưỡng từ 5/5 sang 4/5 giữa các tháng | KPI thay đổi do định nghĩa, không chỉ do người dùng | Versioning và backfill các kỳ so sánh |
| So hai nhóm chỉ bằng mean điểm | Nhóm có missingness khác có thể bị loại khác nhau | Báo n, tỷ lệ scorable, phân phối thiếu và phân tích độ nhạy |
| Kết luận nhân quả từ chênh lệch điểm | Thiếu biến nhiễu hoặc thiết kế ngẫu nhiên | Tách mô tả khỏi kiểm định/tác động nhân quả |
| Coi sáu điểm là sáu người đại diện toàn bộ nền tảng | Sai phạm vi suy rộng và bỏ qua nonresponse | Kiểm tra khung mời, trọng số và cơ chế thiếu |
| Tự impute không lưu provenance | Khó phân biệt đo được và ước đoán | Giữ `raw_answer`, `imputation_method`, `score_rule_version` |

## 21. Bài tập vận dụng

Hãy dùng **đúng 8 phiếu và 5 câu của mục 4**. Các tình huống thay đổi giả định được ghi rõ, không cộng chúng vào dữ liệu chính. Thử tự giải trước khi xem đáp án.

### Bài 1 — Đảo chiều câu phủ định

Với `Q4_scored = 6-Q4_raw`, hãy tính điểm Q4 sau đảo cho **R01**, **R04**, **R07** và **R08**. Nếu quên đảo Q4, điểm 0–100 của R07 (chỉ dùng bốn câu hợp lệ) sẽ lệch bao nhiêu?

### Bài 2 — Đếm độ thiếu theo phiếu và theo câu

Tính `n_answered` của cả tám người; số ô trả lời hợp lệ trong tổng 40 ô; tỷ lệ thiếu của **Q2** và **Q3**; số phiếu 5/5, 4/5, 3/5 và 0/5. Vì sao `30/40` không phải tỷ lệ người tham gia khảo sát?

### Bài 3 — Tính điểm với ngưỡng 4/5

Tính **available mean** và **điểm 0–100 được công bố** cho R01, R02, R03, R04, R06 và R07. Với R04 và R06, nêu **lý do không chấm** thay vì gán điểm 0.

### Bài 4 — Quy đổi tổng điểm

Với R02 và R03, tính tổng các câu có điểm sau đảo và **tổng quy đổi năm câu** theo `5/n_answered × observed_sum`. Tổng quy đổi có nhất thiết là số nguyên hoặc là tổng điểm thực tế chưa quan sát không?

### Bài 5 — Độ nhạy theo ngưỡng

Tính mean điểm 0–100 khi (a) chỉ nhận phiếu **5/5**, (b) nhận phiếu **ít nhất 4/5**, (c) nhận phiếu **ít nhất 1/5**. Giải thích tại sao ba mean không thể coi là ba kết quả cùng một tập người.

### Bài 6 — Giới hạn thấp–cao

Giả định **mọi câu thiếu** có thể nhận một giá trị thật từ 1 đến 5 trên cùng thang sau đảo chiều. Tính **điểm 0–100 thấp nhất và cao nhất** có thể có nếu R04 thực sự trả lời đủ năm câu; tính **hai biên mean cho cả tám phiếu**. Đây có phải khoảng tin cậy 95% không?

### Bài 7 — Routing và “không áp dụng”

Một phiên bản mới có câu Q6 chỉ hiện với người đã sử dụng tính năng đặt lịch. Một người chưa sử dụng không thấy Q6. Có nên đưa Q6 vào mẫu số thiếu câu của người ấy và tính `n_answered/6` không? Hãy nêu ít nhất **hai phương án thiết kế chỉ số** có thể bảo vệ ý nghĩa đo.

### Bài 8 — Quyết định về câu trọng yếu

Giả sử bộ thang đo được thay đổi: Q4 trở thành câu **bắt buộc có trả lời hợp lệ**, ngoài ngưỡng ít nhất 4/5. Một người trả lời Q1, Q2, Q3, Q5 nhưng bỏ Q4. Theo rule mới có được chấm không? Vì sao chỉ nhìn `n_answered=4` là chưa đủ?

### Bài 9 — Thiếu không ngẫu nhiên

Khảo sát có bằng chứng rằng người có trải nghiệm liên hệ rất tệ thường bỏ qua Q3. Có thể tin rằng `available-item mean` của những người trả lời đủ bốn câu luôn không thiên lệch cho cả năm câu không? Hãy đề xuất **hai việc kiểm tra** và **một cách phân tích độ nhạy** phù hợp.

### Bài 10 — Viết thông điệp KPI có giới hạn

Viết 3–4 câu cho người quản lý nêu **tập phiếu**, **quy tắc 4/5**, **mean trên phiếu chấm được**, **độ phủ chấm**, **câu đảo chiều** và lý do không suy rộng đến toàn bộ người được mời.

<details>
<summary>Đáp án và giải thích</summary>

**Bài 1:** R01: `6-2=4`; R04: `6-1=5`; R07: `6-5=1`; R08: `6-4=2`. Với R07, điểm đúng từ `4,4,5,1` là mean `3,5` → **62,5/100**. Không đảo Q4 sẽ dùng `4,4,5,5`, mean `4,5` → **87,5/100**, lệch **25 điểm**.

**Bài 2:** `n_answered` lần lượt **5, 4, 4, 3, 5, 0, 4, 5**. Có **30/40 ô** trả lời, tỷ lệ thiếu **10/40=25%**. Q2 thiếu **3/8=37,5%**, Q3 thiếu **3/8=37,5%**. Phân phối số phiếu **5/5:3**, **4/5:3**, **3/5:1**, **0/5:1**. `30/40` là tỷ lệ ô được điền, không phải tỷ lệ người trong danh sách mời đã trả lời.

**Bài 3:** R01: mean `22/5=4,4` → **85,00**. R02: `14/4=3,5` → **62,50**. R03: `9/4=2,25` → **31,25**. R04: available mean `15/3=5` nhưng **không có điểm công bố** vì chỉ 3/5. R06: mean **NA** và score **NA** vì 0/5. R07: `14/4=3,5` → **62,50**.

**Bài 4:** R02 tổng quan sát **14**, prorated `5×14/4=17,5`; R03 tổng quan sát **9**, prorated `5×9/4=11,25`. Không nhất thiết nguyên và **không phải tổng điểm đã thực sự ghi nhận** của năm câu; đây là ước tính theo quy ước.

**Bài 5:** Complete-case 5/5: **3 phiếu**, mean `(85+50+15)/3=50,00`. Ít nhất 4/5: **6 phiếu**, mean `306,25/6≈51,04`. Ít nhất 1/5: **7 phiếu**, thêm R04 có điểm 100, mean `406,25/7≈58,04`. Các quy tắc chọn **các tập phiếu khác nhau**.

**Bài 6:** R04 có tổng đã quan sát **15** trên ba câu; hai câu thiếu nếu đều là 1 thì điểm đầy đủ `(15+2)/5=3,4` → **60/100**, nếu đều là 5 thì `(15+10)/5=5` → **100/100**. Mean thấp nhất cả 8: **41,875/100**; cao nhất **66,875/100**. Đó là **giới hạn logic theo thang điểm** với giả định nêu rõ, **không** phải khoảng tin cậy 95%.

**Bài 7:** Không tự coi Q6 là câu bị người trả lời bỏ qua vì nó **không áp dụng và không được hiển thị**. Có thể (a) giữ **thang cốt lõi Q1–Q5** để mọi người so được, Q6 báo như **chỉ số phụ** cho nhóm đã dùng tính năng; hoặc (b) thiết kế **thang riêng cho nhóm eligible Q6**, báo hai dân số/phiên bản chỉ số và chuẩn hóa có kiểm chứng, không trộn điểm như thể cùng bộ sáu câu.

**Bài 8:** **Không chấm**, dù có 4/5 câu, vì Q4 là câu bắt buộc theo phiên bản rule mới. `n_answered` chỉ cho biết độ đầy đủ về số lượng, không đủ cho **nội dung trọng yếu**.

**Bài 9:** Không thể bảo đảm không thiên lệch; nếu bỏ Q3 liên quan giá trị Q3 chưa quan sát, một trung bình trên câu đã trả lời có thể **cao giả**. Kiểm tra tỷ lệ thiếu Q3 theo mức điểm những câu khác, thiết bị/phiên bản khảo sát; đối soát hành vi thời gian phản hồi được ghi nhận độc lập nếu có. Thực hiện kịch bản giả định điểm Q3 còn thiếu **thấp hơn** điểm đã quan sát từ một mức đến vài mức, hoặc tính giới hạn 1–5 rồi theo dõi mức kết luận thay đổi.

**Bài 10:** Mẫu: “Có **8 phiếu khảo sát giả định** được ghi nhận, trong đó **6 phiếu (75%)** có ít nhất **4/5 câu hợp lệ** và được chấm. Với sáu phiếu đủ điều kiện, mean điểm trải nghiệm là **51,04/100**, sau khi đảo chiều câu phủ định **Q4**. Hai phiếu không đủ câu được giữ trạng thái thiếu dữ liệu, không được gán điểm 0. Vì chưa có số lời mời, thiết kế lấy mẫu và giả định về thiếu câu, kết quả này không tự đại diện cho toàn bộ người dùng được mời.”

</details>

## 22. Checklist triển khai chỉ số khảo sát

- [ ] Tôi đã xác định **khái niệm muốn đo**, đối tượng, grain, kỳ, phiên bản bảng hỏi và dân số mục tiêu.
- [ ] Đã kiểm tra bộ câu có **manual chấm điểm chính thức** hay không và tuân thủ quy tắc nếu có.
- [ ] Đã lưu **giá trị thô** và thực hiện đảo chiều đúng câu/ngưỡng, giữ missing nguyên dạng.
- [ ] Đã phân biệt **bỏ câu**, **từ chối**, **không biết**, **routing not applicable**, **không hiển thị** và **chưa hoàn tất**.
- [ ] Đã kiểm tra miền câu trả lời 1–5; không tự xử lý mã sentinel `99` như điểm 99.
- [ ] Đã chốt ngưỡng **4/5** (hoặc ngưỡng khác có căn cứ) **trước** khi xem kết quả và ghi phiên bản rule.
- [ ] Đã kiểm tra những câu **bắt buộc** nếu bộ thang có nội dung trọng yếu.
- [ ] Các phiếu dưới ngưỡng có **`score = NA` và lý do rõ**, không tự động thành 0.
- [ ] Điểm 0–100 được biến đổi từ **trung bình sau đảo chiều**; không trộn thang với tổng 5–25.
- [ ] Đã giữ **`n_answered`, `n_missing`, `score_status`** và kiểm tra phiếu trùng khóa.
- [ ] Đã đối soát số phiếu, số ô có điểm, tỷ lệ thiếu theo câu và tỷ lệ đủ điều kiện chấm.
- [ ] Đã so sánh kết quả với **complete-case** hoặc ngưỡng khác như **phân tích độ nhạy**, không đổi định nghĩa âm thầm.
- [ ] Đã kiểm tra missingness theo câu, nhóm, thiết bị, phiên bản và kỳ để tìm lỗi quy trình.
- [ ] Nếu dùng imputation/trọng số khảo sát, có **estimand, giả định, dữ liệu hỗ trợ và quy trình gộp bất định**.
- [ ] Dashboard luôn hiển thị **n phiếu có điểm, n phiếu chưa chấm, mẫu số và phiên bản metric** bên cạnh mean.
- [ ] Không suy luận điểm của người không trả lời hoặc tác động nhân quả chỉ từ các điểm quan sát.
- [ ] Dữ liệu định danh được quản lý đúng quyền; báo cáo tổng hợp không lộ trả lời cá nhân không cần thiết.

## 23. Ghi nhớ

**Chọn quy tắc tính điểm trước khi xử lý dữ liệu thiếu.** Một ô trống không phải điểm 0, không nhất thiết là mức trung lập và có thể xuất phát từ **bỏ câu, từ chối, phân nhánh hợp lệ, lỗi giao diện hoặc dữ liệu đến muộn**. Hãy xác định câu nào áp dụng cho từng người, kiểm tra giá trị hợp lệ, đảo chiều các câu nghịch, rồi mới đếm số câu có thể chấm.

Với bộ dữ liệu minh họa **8 phiếu × 5 câu**, có **30/40 ô trả lời**, **6 phiếu đạt ngưỡng 4/5** và mean **51,04/100 trên đúng sáu phiếu đó**. Nếu chỉ chấm phiếu 5/5, mean là **50,00** trên ba phiếu; nếu bỏ ngưỡng thực chất và chấm cả R04, mean tăng lên **58,04** trên bảy phiếu. Sự khác nhau cho thấy **quy tắc xử lý thiếu dữ liệu là một phần của định nghĩa KPI**, không phải bước kỹ thuật vô hại. Một báo cáo **DATA_ANALYTICS** có căn cứ phải giữ rõ **thang đo, hướng câu, ngưỡng chấm, mẫu số, tỷ lệ thiếu, phân tích độ nhạy và giới hạn suy rộng**.
