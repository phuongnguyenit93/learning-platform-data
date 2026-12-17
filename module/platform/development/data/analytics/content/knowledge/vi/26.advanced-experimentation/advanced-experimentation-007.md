# Kiểm soát kết luận sai khi so sánh nhiều biến thể và phân khúc

Một thử nghiệm A/B thông thường so **một phiên bản mới với một đối chứng**. Nhưng trong sản phẩm thực tế, đội ngũ có thể chạy đồng thời **A/B/C/D**: ba biến thể của giao diện gửi liên hệ, rồi kiểm tra riêng nhóm người dùng mới, người quay lại, thiết bị, thị trường hoặc loại bất động sản. Nếu chỉ chọn **p-value nhỏ nhất**, rất dễ tuyên bố một biến thể “thắng” vì dao động ngẫu nhiên, ngay cả khi **không có biến thể nào thật sự tốt hơn**.

Bài này thuộc chương **Thử nghiệm nâng cao** của dịch vụ **DATA_ANALYTICS**. Mục tiêu là chuyển câu hỏi kinh doanh thành **kế hoạch phân tích nhiều phép so sánh**, sử dụng Python hoặc R để ước lượng, kiểm định và phân tích độ nhạy, rồi đưa ra khuyến nghị có căn cứ. Trọng tâm không phải làm mọi p-value trở nên “đẹp”, mà là **kiểm soát rủi ro kết luận sai**, phân biệt câu hỏi khẳng định (*confirmatory*) với câu hỏi khám phá (*exploratory*), và diễn giải đúng các khác biệt theo phân khúc.

Các kênh, số người và kết quả trong bài là **một thử nghiệm giả định trên nền tảng cho thuê**, được dựng để học và tự kiểm tra số học. Chúng **không phải kết quả thử nghiệm nội bộ hay số liệu vận hành thực tế**.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **kiểm định đơn lẻ**, **họ giả thuyết (family of hypotheses)** và **vấn đề nhiều phép thử (multiple testing)**.
2. Diễn giải **false positive**, **type I error**, **family-wise error rate (FWER)** và **false discovery rate (FDR)**, không nhầm hai loại rủi ro.
3. Xác định **ba so sánh chính** của thử nghiệm bốn biến thể với một đối chứng chung, trước khi xem kết quả.
4. Áp dụng **Bonferroni, Holm** và biết khi nào **Benjamini–Hochberg (BH)** hữu ích; hiểu các giả định và giới hạn.
5. Phân biệt **p-value không điều chỉnh**, **p-value điều chỉnh** và **khoảng tin cậy đồng thời**.
6. Phân biệt **hiệu ứng trong phân khúc** với **kiểm định tương tác/khác biệt hiệu ứng giữa phân khúc**.
7. Tránh **subgroup fishing**, chọn biến thể thắng hậu nghiệm, thay primary metric, dừng sớm theo p-value và báo cáo chọn lọc.
8. Tổ chức phân tích theo **pre-analysis plan**, **gatekeeping** và các guardrail có vai trò khác nhau.
9. Dùng **pandas/SciPy/statsmodels** và **base R** để tính tỷ lệ, hiệu số, p-value, Holm/BH, kiểm định chung và ví dụ tương tác.
10. Viết một bản kết luận cho quản lý nêu rõ **tác động, độ bất định, tập phép thử, loại điều chỉnh và giới hạn**, không công bố thắng khi chưa đủ căn cứ.

## 2. Tình huống kinh doanh và hợp đồng thử nghiệm

Giả sử nền tảng cho thuê muốn tối ưu giao diện gửi **yêu cầu liên hệ hợp lệ**. Có bốn nhánh:

| Arm | Giao diện giả định | Vai trò |
| --- | --- | --- |
| **A** | Luồng liên hệ hiện tại | **Control** |
| **B** | Luồng mới, giải thích các bước rõ hơn | Candidate 1 |
| **C** | Luồng mới, mẫu điền ngắn hơn | Candidate 2 |
| **D** | Luồng mới, nút hành động nổi bật hơn | Candidate 3 |

Người dùng đủ điều kiện được gán ngẫu nhiên **đúng một arm** ở thời điểm `t0`. Biến phân khúc `prior_segment` được định nghĩa **trước `t0`**:

- `new`: người chưa gửi yêu cầu liên hệ trước thí nghiệm theo cửa sổ định nghĩa trước;
- `returning`: người đã có hoạt động liên hệ trước thí nghiệm theo cùng quy tắc.

**Hợp đồng dữ liệu và phân tích:**

| Thuộc tính | Quy tắc trong bài |
| --- | --- |
| **Unit randomization** | Một `user_id`, gán một lần, cố định arm trong 7 ngày |
| **Grain phân tích** | Một người, không phải số phiên hoặc số lần nhấp |
| **Eligibility** | Người tìm thuê hợp lệ tại `t0`; điều kiện xác định trước assignment |
| **Outcome chính `Y`** | `converted_7d=1` nếu có ≥1 `valid_contact_submitted` trong `[t0,t0+7 ngày)`, ngược lại 0 khi log hoàn chỉnh |
| **Assignment `Z`** | Một trong A, B, C, D; phân ngẫu nhiên cấp người |
| **Phân bổ mục tiêu** | A:B:C:D = **1:1:1:1**, có cân bằng số người giữa các tầng `prior_segment` trong ví dụ |
| **Estimand chính** | Chênh lệch **xác suất chuyển đổi theo assignment (ITT)** của mỗi B/C/D so với A |
| **Đơn vị hiệu ứng** | **Điểm phần trăm** của tỷ lệ người chuyển đổi |
| **Họ primary** | **Ba kiểm định hai phía**: B−A, C−A, D−A |
| **Kiểm soát lỗi primary** | **FWER = 5%** bằng **Holm step-down** |
| **Subgroup** | Mô tả/khám phá theo `new` và `returning`; không tự đưa thành phát hiện xác nhận |
| **Follow-up** | Đủ 7 ngày và log đã xác minh cho toàn bộ người trong ví dụ |
| **Guardrails** | Spam, liên hệ không hợp lệ, lỗi gửi, độ trễ, chi phí hỗ trợ — phải định nghĩa cụ thể nếu chạy thật |

**Ngưỡng `\alpha=0,05` của FWER** là **quy tắc suy luận đã chọn**, không phải ngưỡng lợi ích kinh doanh. Một hiệu ứng có ý nghĩa thống kê vẫn có thể quá nhỏ để triển khai; một hiệu ứng không được xác nhận vẫn có thể có giá trị để nghiên cứu tiếp.

### 2.1. Các định nghĩa không được đổi sau khi nhìn kết quả

- **Ai đủ điều kiện** và người thuộc `new`/`returning` được xác định thế nào?
- **Người được gán** hay **người thực sự dùng phiên bản** là mẫu chính? Bài chọn **assignment/ITT**.
- Event nào được tính “liên hệ hợp lệ”? Có chống trùng và loại spam theo quy tắc cố định không?
- Cửa sổ tính từ **assignment `t0`**, không phải lúc nhấp hoặc gửi liên hệ.
- Các so sánh nào **primary**, các phân khúc nào **pre-specified**, các kiểm định nào **exploratory**?
- Chọn cách điều chỉnh trước khi xem p-value: **Holm FWER 5%** cho ba so sánh chính.

Chỉnh một trong các định nghĩa trên sau khi biết kết quả có thể thay cả **mẫu số, estimand, số phép thử và phân phối p-value**. Những thay đổi phân tích sau khi xem số liệu phải được gắn nhãn **exploratory/sensitivity**, không giả vờ là kế hoạch xác nhận ban đầu.

## 3. Dữ liệu tổng hợp bốn arm × hai phân khúc

Mỗi arm có **2.000 người**, gồm **1.000 new** và **1.000 returning**, tổng cộng **8.000 người**. Một người chỉ đóng góp một kết quả 0/1 cho thí nghiệm này. Số liệu được **ấn định nhằm minh họa**:

| Phân khúc trước `t0` | Arm | Người đã gán | Có liên hệ hợp lệ | Không chuyển đổi | Tỷ lệ |
| --- | --- | ---: | ---: | ---: | ---: |
| **new** | **A** | 1.000 | 100 | 900 | **10,0%** |
| new | B | 1.000 | 135 | 865 | **13,5%** |
| new | C | 1.000 | 120 | 880 | **12,0%** |
| new | D | 1.000 | 100 | 900 | **10,0%** |
| **returning** | **A** | 1.000 | 300 | 700 | **30,0%** |
| returning | B | 1.000 | 325 | 675 | **32,5%** |
| returning | C | 1.000 | 310 | 690 | **31,0%** |
| returning | D | 1.000 | 360 | 640 | **36,0%** |

**Đối soát:**

- Mỗi arm có `1.000+1.000=2.000` người; `n_A=n_B=n_C=n_D=2.000`.
- Tổng **8.000** người độc lập theo đơn vị phân nhóm, nếu cơ chế ngẫu nhiên hóa giả định được thực thi đúng.
- Tổng chuyển đổi: A `100+300=400`; B `135+325=460`; C `120+310=430`; D `100+360=460`.
- Cả thử nghiệm có `400+460+430+460=1.750` người chuyển đổi và **6.250 người** không chuyển đổi.
- Mỗi người thuộc một arm và một phân khúc **đã xác định từ trước**; không lấy “người có nhiều phiên sau thử nghiệm” làm phân khúc nền.

**Quan trọng:** việc dựng bảng có số người cân bằng không phải bằng chứng A/B thật đã randomize hợp lệ. Khi dùng dữ liệu thật, cần kiểm toán `assignment_log`, eligibility, sample ratio mismatch (SRM), trùng `user_id`, outcome completeness và contamination.

## 4. Tỷ lệ và hiệu số ITT: bước tính chưa điều chỉnh

Theo cả hai phân khúc gộp lại:

| Arm | Người | Chuyển đổi | `\hat p` | So với A |
| --- | ---: | ---: | ---: | ---: |
| **A** | 2.000 | 400 | **20,0%** | Reference |
| **B** | 2.000 | 460 | **23,0%** | **+3,0 điểm phần trăm** |
| **C** | 2.000 | 430 | **21,5%** | **+1,5 điểm phần trăm** |
| **D** | 2.000 | 460 | **23,0%** | **+3,0 điểm phần trăm** |

Đặt `p_A,p_B,p_C,p_D` là xác suất chuyển đổi trong dân số thử nghiệm dưới **assignment** tương ứng. Ba hiệu số mẫu:

\[
\widehat\Delta_{B-A}=\frac{460}{2000}-\frac{400}{2000}=0{,}03,
\]
\[
\widehat\Delta_{C-A}=\frac{430}{2000}-\frac{400}{2000}=0{,}015,
\]
\[
\widehat\Delta_{D-A}=\frac{460}{2000}-\frac{400}{2000}=0{,}03.
\]

Kết quả lần lượt là **+3,0**, **+1,5** và **+3,0 điểm phần trăm**. Chúng là **ước lượng điểm từ một lần phân nhóm**, có sai số. Chưa có căn cứ để nói B hay D chắc chắn thắng chỉ vì hiệu số dương.

### 4.1. Điểm phần trăm không bằng phần trăm tăng tương đối

Với B hoặc D, tỷ lệ tăng từ **20% lên 23%**:

\[
\text{Hiệu số tuyệt đối}=23\%-20\%=3\ \text{điểm phần trăm},
\]
\[
\text{Tăng tương đối}=(23\%-20\%)/20\%=15\%.
\]

**+3 điểm phần trăm** và **+15% tương đối** đều đúng nhưng trả lời hai câu hỏi về đơn vị khác nhau. Không dùng chúng thay nhau khi so ngưỡng kinh doanh hoặc báo uplift.

## 5. Vì sao thử càng nhiều biến thể càng dễ có “người thắng giả”?

Nếu một kiểm định được thiết kế với **type I error `\alpha=5\%`** và giả thuyết không thật sự đúng, có xác suất 5% bác bỏ sai (với kiểm định được hiệu chuẩn, trong điều kiện giả thuyết không). Khi chạy **nhiều kiểm định** và gọi thắng nếu **bất kỳ** p-value nào nhỏ hơn 0,05, xác suất có ít nhất một báo động giả có thể tăng.

Trong trường hợp đơn giản **`m` phép thử độc lập** và **tất cả giả thuyết không đều đúng**:

\[
P(\text{ít nhất một false positive})
=1-(1-\alpha)^m.
\]

| Số phép thử độc lập `m` | `1-0,95^m`, giả định mọi `H_0` đúng |
| ---: | ---: |
| 1 | **5,00%** |
| 3 | **14,26%** |
| 6 | **26,49%** |
| 9 | **36,98%** |
| 20 | **64,15%** |

**Không áp trực tiếp những phần trăm này cho ví dụ có đối chứng chung.** Các so sánh B−A, C−A, D−A **tương quan** vì đều dùng A, nên giả định độc lập **không đúng**. Công thức trên chỉ minh họa cơ chế “tìm kiếm nhiều cơ hội” làm tăng lỗi; phương pháp điều chỉnh thực tế phải xét phạm vi family và điều kiện áp dụng.

### 5.1. “Chỉ có ba biến thể” nhưng vẫn hàng chục phép thử

Nếu đội sản phẩm xem ba so sánh B/C/D với A, rồi tách theo `new`, `returning`, thiết bị iOS/Android và năm thị trường, sẽ có rất nhiều cơ hội xuất hiện p-value nhỏ. Mỗi lần thử thêm một phân khúc sau khi thấy kết quả cũng là **một quyết định phân tích**, ngay cả khi người đọc chỉ thấy ba bảng được chọn để báo cáo.

**Không được đếm family bằng số dòng cuối cùng trình bày**, nếu trước đó đã rà nhiều so sánh để chọn những dòng thuận lợi.

## 6. FWER, FDR và false-positive rate: ba khái niệm khác nhau

Gọi `V` là số giả thuyết không bị bác bỏ sai (*false discoveries*), `R` là tổng số giả thuyết bị bác bỏ (*discoveries*).

### 6.1. Family-wise error rate (FWER)

\[
\mathrm{FWER}=P(V\ge1).
\]

FWER là xác suất **có ít nhất một kết luận bác bỏ sai trong họ kiểm định đã định**, xét các cấu hình giả thuyết không. Kiểm soát **FWER≤5%** phù hợp khi muốn giảm rủi ro công bố bất kỳ biến thể thắng sai nào trong một danh sách quyết định quan trọng.

### 6.2. False discovery rate (FDR)

\[
\mathrm{FDR}
=E\left[\frac{V}{\max(R,1)}\right].
\]

FDR là **kỳ vọng tỷ lệ phát hiện sai trong các phát hiện được công bố**, không phải xác suất “mỗi phát hiện riêng lẻ sai ≤5%”, và cũng không nhất thiết kiểm soát xác suất có **bất kỳ** false positive nào. FDR thường hữu ích khi **khám phá nhiều giả thuyết** và chấp nhận một số phát hiện sai trong danh sách cần xác minh tiếp.

### 6.3. Error rate của một kiểm định

Một kiểm định đơn lẻ ở `\alpha=0,05` nhắm kiểm soát type I error **của chính giả thuyết đó**, không tự kiểm soát **FWER cho ba hay ba mươi giả thuyết**.

| Mục tiêu kinh doanh/phân tích | Quy tắc thường cân nhắc |
| --- | --- |
| Chọn biến thể để **công bố thắng và triển khai** với rủi ro sai thấp | **FWER** bằng Holm/Bonferroni hoặc thiết kế nhiều nhánh phù hợp |
| Tạo danh sách **phân khúc tiềm năng** để nghiên cứu sau | **FDR** nếu giả định và kế hoạch phù hợp, hoặc trình bày exploratory |
| Chọn một primary contrast duy nhất được chốt trước | Một kiểm định đúng `\alpha`, kèm kế hoạch guardrail/giám sát |
| Liên tục quan sát kết quả để dừng sớm | Thiết kế **sequential/always-valid** riêng, không chỉ điều chỉnh m |

**Không có quy tắc “FDR luôn kém hơn FWER”.** Chúng kiểm soát **hai đại lượng khác nhau** và phục vụ mức chấp nhận rủi ro khác nhau.

## 7. Định nghĩa family trước khi tính p-value

Trong ví dụ, family primary gồm:

\[
H_{0,B}:p_B=p_A,\qquad
H_{0,C}:p_C=p_A,\qquad
H_{0,D}:p_D=p_A.
\]

Ba so sánh này cùng trả lời câu hỏi **“biến thể nào khác Control về conversion 7 ngày?”**, nên việc điều chỉnh theo một family **có lý do từ quyết định kinh doanh**.

Các câu hỏi khác:

- **Global/omnibus:** có **bất kỳ khác biệt** nào giữa bốn arm?
- **Subgroup:** hiệu số B−A, C−A, D−A trong `new` hoặc `returning`?
- **Interaction:** hiệu số tác động của một arm **có khác giữa new và returning** không?
- **Guardrail:** spam, liên hệ sai, độ trễ, chi phí có xấu đi vượt ngưỡng không?
- **Secondary outcome:** số liên hệ trung bình, thời gian tương tác, quay lại ngày 14?

Các nhóm câu hỏi trên **không tự thuộc một family duy nhất hoặc các family độc lập**. Cần chốt **vai trò của từng nhóm phép thử và cách phân bổ alpha** từ trước. Đừng tự tách từng kiểm định thành “một family mới” sau khi nhìn p-value để tránh điều chỉnh.

### 7.1. Một pre-analysis plan tối thiểu

1. **Primary:** ba kiểm định hai phía B−A, C−A, D−A trên tỷ lệ ITT 7 ngày.
2. **Multiplicity:** Holm **FWER 5%** cho **cả ba**.
3. **Omnibus:** báo như chẩn đoán bổ sung; nếu chọn gatekeeping, phải xác định rõ đó là quy trình quyết định trước.
4. **Subgroups:** chỉ `new`/`returning` được định nghĩa trước; **khám phá**, không dùng p-value riêng để xác nhận thắng.
5. **Heterogeneity:** xem ba tương tác arm × prior_segment trên thang **hiệu số xác suất** nếu có cỡ mẫu đủ; ghi nhận tính exploratory.
6. **Guardrails:** theo dõi spam, độ trễ, lỗi gửi theo ngưỡng thực dụng đã chọn; không đánh đồng “không significant” với “an toàn”.
7. **Stopping:** thời gian/cỡ mẫu kế hoạch, phương pháp nếu có interim looks.
8. **Decision:** chỉ tuyên bố biến thể vượt A theo chuẩn primary nếu kiểm định điều chỉnh đạt và hiệu ứng có ý nghĩa kinh doanh, guardrails chấp nhận được.

## 8. Từ dữ liệu sang p-value riêng của từng biến thể

Trong ví dụ, dùng kiểm định z hai tỷ lệ **hai phía** cho từng so sánh với A, coi người dùng được randomize độc lập và outcome nhị phân. Đối với hai nhóm có `x_1,n_1,x_0,n_0`:

\[
\widehat p_1=x_1/n_1,\quad
\widehat p_0=x_0/n_0,\quad
\widehat p_{\mathrm{pool}}=(x_1+x_0)/(n_1+n_0).
\]

Sai số chuẩn dưới `H_0:p_1=p_0`:

\[
SE_0
=\sqrt{\widehat p_{\mathrm{pool}}
(1-\widehat p_{\mathrm{pool}})
\left(\frac{1}{n_1}+\frac{1}{n_0}\right)}.
\]

Thống kê:

\[
z=(\widehat p_1-\widehat p_0)/SE_0,\qquad
p=2P(Z_{\mathcal N(0,1)}\ge|z|).
\]

Kết quả gần đúng:

| Contrast | Hiệu số ITT | z (gần đúng) | p hai phía **chưa điều chỉnh** |
| --- | ---: | ---: | ---: |
| B−A | **+3,0 đ.%** | **2,309** | **0,0209** |
| C−A | **+1,5 đ.%** | **1,170** | **0,2421** |
| D−A | **+3,0 đ.%** | **2,309** | **0,0209** |

Nếu coi mỗi p-value là một bài toán riêng và dùng ngưỡng `0,05`, B và D **có vẻ** thắng. Nhưng ta đã trao cho thử nghiệm **ba cơ hội** để tìm ra một kết quả như thế. Cần áp quy tắc kiểm soát family **đã định trước**.

**Không suy luận từ p-value rằng xác suất giả thuyết không đúng là 97,91%.** P-value tính mức cực đoan của thống kê dưới giả thuyết không và mô hình thống kê đã chọn.

## 9. Bonferroni: đơn giản, kiểm soát FWER mạnh

Với `m=3` so sánh primary, Bonferroni yêu cầu:

\[
p_j\le\alpha/m=0{,}05/3\approx0{,}0167.
\]

Hoặc p-value Bonferroni điều chỉnh:

\[
p^{\mathrm{Bonf}}_j=\min(1,m p_j).
\]

| Contrast | p riêng | p Bonferroni điều chỉnh | Có bác bỏ ở FWER 5%? |
| --- | ---: | ---: | --- |
| B−A | 0,0209 | **≈0,0628** | **Không** |
| C−A | 0,2421 | **≈0,7263** | Không |
| D−A | 0,0209 | **≈0,0628** | **Không** |

**Bonferroni kiểm soát FWER cho family có p-value hợp lệ ngay cả khi các phép thử phụ thuộc**, nhờ chặn trên xác suất qua bất đẳng thức hợp (*union bound*). Nó có thể khá bảo thủ, đặc biệt khi nhiều phép thử tương quan hoặc nhiều giả thuyết thực sự không đúng.

Không nên gọi kết quả “bằng 0”. Ta vẫn quan sát **ước lượng +3 điểm phần trăm** cho B/D, chỉ là **chưa đủ điều kiện khẳng định theo ngưỡng FWER đã chọn**.

## 10. Holm step-down: quy tắc FWER chính của ví dụ

**Holm–Bonferroni** sắp p-value tăng dần:

\[
p_{(1)}\le p_{(2)}\le \cdots\le p_{(m)}.
\]

Với `m=3`, lần lượt so:

- `p_{(1)}` với `0,05/3≈0,0167`;
- nếu qua, so `p_{(2)}` với `0,05/2=0,025`;
- nếu tiếp tục qua, so `p_{(3)}` với `0,05`.

**Dừng tại lần đầu không vượt ngưỡng**: giả thuyết đó và tất cả giả thuyết còn lại **không bị bác bỏ** theo quy trình Holm.

Ở ví dụ:

1. Hai p nhỏ nhất đều khoảng **0,0209** (B−A và D−A; thứ tự giữa chúng không làm đổi kết quả).
2. `0,0209>0,0167`, nên **dừng ở bước một**.
3. Không có contrast primary nào qua quy trình **Holm FWER 5%**.

P-value Holm điều chỉnh gần đúng:

| Contrast | p chưa điều chỉnh | p Holm điều chỉnh | Quyết định ở FWER 5% |
| --- | ---: | ---: | --- |
| **B−A** | 0,0209 | **≈0,0628** | **Chưa bác bỏ `H_{0,B}`** |
| C−A | 0,2421 | **≈0,2421** | Chưa bác bỏ `H_{0,C}` |
| **D−A** | 0,0209 | **≈0,0628** | **Chưa bác bỏ `H_{0,D}`** |

Khác Bonferroni, Holm có **ngưỡng theo thứ tự** và thường không kém mạnh hơn Bonferroni; **FWER mạnh** vẫn được kiểm soát dưới phụ thuộc tùy ý khi các p-value thành phần hợp lệ.

### 10.1. Vì sao p Holm của C không phải 3×0,2421?

Holm điều chỉnh p theo **thứ tự và tính đơn điệu tích lũy**, không đơn giản nhân tất cả p với m. Với p tăng dần `0,0209;0,0209;0,2421`, p điều chỉnh lần lượt khoảng `0,0628;0,0628;0,2421`.

**Không** báo p Bonferroni của C `0,7263` nhưng lại gọi đó là “Holm”. Hai phép điều chỉnh đều kiểm soát FWER nhưng quy tắc khác nhau.

## 11. Benjamini–Hochberg (BH): kiểm soát FDR cho khám phá

Nếu mục tiêu là **đề xuất danh sách ứng viên để kiểm tra tiếp** và chấp nhận kiểm soát **FDR** thay vì rủi ro có bất kỳ false winner, có thể cân nhắc quy trình **BH**.

Sắp p tăng dần, tìm `k` lớn nhất thỏa:

\[
p_{(k)}\le(k/m)q,
\]

với `q=0,05`. Khi tồn tại `k`, BH bác bỏ **tất cả** các giả thuyết có vị trí `1,\dots,k` trong thứ tự đó.

Với ba p-value `0,0209;0,0209;0,2421`, các ngưỡng theo vị trí là `0,0167;0,0333;0,05`. Vị trí **k=2** đạt vì `0,0209\le0,0333`, còn vị trí 3 không đạt. BH cho hai phát hiện **B và D** ở mức FDR quy ước `q=5\%`.

| Contrast | p chưa điều chỉnh | p BH điều chỉnh (*q-value BH*) | Kết luận theo BH `q=5\%` |
| --- | ---: | ---: | --- |
| B−A | 0,0209 | **≈0,0314** | Được chọn theo quy trình BH |
| C−A | 0,2421 | **≈0,2421** | Không được chọn |
| D−A | 0,0209 | **≈0,0314** | Được chọn theo quy trình BH |

**Không được đổi từ Holm sang BH sau khi nhìn kết quả rồi tuyên bố “đã xác nhận thắng ở FWER 5%”.** BH và Holm trả lời **hai mức rủi ro khác nhau**. Trong bài, kế hoạch đã chốt **Holm FWER 5%** cho **primary rollout claims**, nên **chưa có biến thể thắng được xác nhận**; kết quả BH chỉ để hiểu mục tiêu FDR hoặc hỗ trợ **khám phá có nhãn rõ**.

### 11.1. Phụ thuộc giữa các phép thử

BH có bảo đảm FDR dưới các điều kiện như **độc lập** hoặc **một số dạng phụ thuộc dương phù hợp (PRDS)**. Các phép thử B−A, C−A, D−A **dùng chung nhóm A**, vì thế **không độc lập**. Dùng BH cho p-value hai phía có tương quan cần xem giả định áp dụng, không khẳng định tự động bảo đảm cho mọi cấu trúc phụ thuộc.

Khi cần bảo đảm rộng hơn với phụ thuộc tùy ý có thể cân nhắc **Benjamini–Yekutieli** bảo thủ hơn; với quyết định rollout nghiêm ngặt, **Holm/Bonferroni** là lựa chọn dễ giải thích. Việc chọn phương pháp phải có **lý do dựa trên mục tiêu quyết định và mô hình phụ thuộc**, không dựa p-value thuận lợi.

### 11.2. “Hai phát hiện ở FDR 5%” không có nghĩa cả hai chắc đúng

FDR điều chỉnh **kỳ vọng tỷ phần kết luận sai trong danh sách được chọn** qua những lần thí nghiệm theo mô hình; không cho xác suất hậu nghiệm đúng/sai của riêng B hay D, cũng không bảo đảm trong một lần chạy sẽ có **đúng 0,1 phát hiện sai**.

## 12. Khoảng tin cậy riêng lẻ và khoảng đồng thời

P-value không phải cách duy nhất để giao tiếp độ bất định. Với hiệu số tỷ lệ, một **khoảng Wald chưa điều chỉnh 95%** minh họa:

\[
SE(\widehat\Delta)
=\sqrt{\frac{\hat p_{\mathrm{arm}}(1-\hat p_{\mathrm{arm}})}{n_{\mathrm{arm}}}
+\frac{\hat p_A(1-\hat p_A)}{n_A}},
\]
\[
\widehat\Delta\pm1{,}96SE(\widehat\Delta).
\]

Với B−A và D−A, `\widehat\Delta=3` điểm phần trăm, `SE≈1,298` điểm phần trăm, nên khoảng 95% **riêng lẻ** khoảng **+0,46 đến +5,54 điểm phần trăm** — **không chứa 0**. Nếu chỉ xem ba khoảng riêng lẻ mà không tính family, người đọc dễ nói “hai người thắng”.

**Khoảng đồng thời Bonferroni** cho ba hiệu số lấy mức tin cậy riêng là `1-\alpha/3=98,333\%`, hay:

\[
\widehat\Delta_j
\pm z_{1-\alpha/(2m)}SE(\widehat\Delta_j),
\quad
m=3,\quad z_{1-0,05/6}\approx2{,}394.
\]

| Contrast | Hiệu số | CI Wald 95% riêng lẻ | CI Bonferroni đồng thời, gần đúng |
| --- | ---: | --- | --- |
| **B−A** | +3,00 đ.% | **[+0,46; +5,54] đ.%** | **[−0,11; +6,11] đ.%** |
| **C−A** | +1,50 đ.% | **[−1,01; +4,01] đ.%** | **[−1,57; +4,57] đ.%** |
| **D−A** | +3,00 đ.% | **[+0,46; +5,54] đ.%** | **[−0,11; +6,11] đ.%** |

Vì **các khoảng đồng thời đều chứa 0**, không có contrast nào được xác nhận khác 0 theo biện pháp Bonferroni FWER 5%. Kết quả nhất quán về quyết định với Holm trên bảng này, dù hai thủ tục không hoàn toàn giống nhau.

**Lưu ý kỹ thuật:** khoảng trên là **Wald gần đúng**, dùng sai số chuẩn **không gộp**; p-value ở mục 8 dùng sai số chuẩn **gộp dưới giả thuyết không**, nên hai phép tính có thể khác chút ở sát ngưỡng. Với tỷ lệ rất thấp, mẫu nhỏ hoặc phân nhóm không độc lập, cần phương pháp CI/kiểm định phù hợp hơn. Bonferroni đảm bảo mức **bao phủ đồng thời ít nhất gần 95%** nếu các khoảng thành phần được hiệu chuẩn đúng, không cần giả định chúng độc lập.

## 13. Kiểm định chung (*omnibus*) cho bốn arm

Trước khi xem từng contrast, có thể kiểm tra:

\[
H_0^{\mathrm{global}}:p_A=p_B=p_C=p_D.
\]

Đối với bảng **4 arm × có/không chuyển đổi**, kiểm định chi-bình-phương Pearson (giả định người dùng độc lập, dữ liệu đủ lớn và bảng hợp lệ) cho ví dụ:

\[
\chi^2\approx7{,}24,\qquad df=3,\qquad p\approx0{,}0646.
\]

Với ngưỡng 5%, **không bác bỏ giả thuyết chung** trong dữ liệu giả định. Không được suy ra bốn tỷ lệ **bằng nhau tuyệt đối**; kết quả chỉ cho thấy bằng chứng chưa đủ theo kiểm định đã chọn.

### 13.1. Gatekeeping có cấu trúc

Một thiết kế *gatekeeping* có thể quy định trước: **chỉ xét các contrast xác nhận nếu global test đạt**; sau đó dùng Holm cho các contrast. Trong ví dụ `p_{\mathrm{global}}\approx0,0646`, cổng global không mở, nên quy trình ấy **không đưa ra công bố thắng**.

Đây là **một kế hoạch khả thi**, không phải luật bắt buộc cho mọi thử nghiệm đa biến thể. Một family ba contrast được kiểm soát bởi Holm từ đầu **không nhất thiết cần một kiểm định global trước**, và thêm gate sau khi xem số liệu không hợp lệ như một quy tắc đã tiền đăng ký. Hãy chốt rõ quy trình nào quyết định triển khai.

### 13.2. Global test không chỉ rõ biến thể nào khác

Ngay cả khi global test bác bỏ, nó chỉ cho bằng chứng **có ít nhất một khác biệt**, không chỉ ra B, C hay D thắng so A. Để gắn tên biến thể, vẫn cần **các so sánh cụ thể và cách kiểm soát đa kiểm định**. Global test cũng có thể có độ nhạy khác các contrast đã định, nên không được coi nó thay mọi câu hỏi sản phẩm.

## 14. Phân khúc: kiểm tra trước can thiệp và không “đào p-value”

`new` và `returning` được xác định **trước assignment**, bằng quy tắc nguồn đã chốt. Không thay `prior_segment` bằng “người có ít nhất ba phiên **sau khi được gán**”; một phân khúc hậu treatment có thể là **mediator/collider**, làm mất ý nghĩa so sánh ngẫu nhiên theo quần thể ban đầu.

Hiệu số theo phân khúc từ bảng mục 3:

| Phân khúc | B−A | C−A | D−A |
| --- | ---: | ---: | ---: |
| **new** | **+3,5 đ.%** | **+2,0 đ.%** | **0,0 đ.%** |
| **returning** | **+2,5 đ.%** | **+1,0 đ.%** | **+6,0 đ.%** |

Chẳng hạn D có **tổng hiệu số +3 điểm phần trăm**, nhưng **0 điểm phần trăm ở new** và **+6 điểm phần trăm ở returning**. Đây là dấu hiệu **có thể có dị biệt hiệu ứng**, cần kiểm định **khác biệt hiệu ứng giữa phân khúc**, chứ không thể chỉ nhìn p-value trong returning.

**Các hiệu số trong bảng chỉ là ước lượng mẫu.** Vì phần subgroup được gắn **exploratory** trong kế hoạch bài, không được lấy ô nào có p nhỏ nhất rồi công bố “biến thể thắng chính thức cho phân khúc”.

## 15. “Significant ở nhóm này, không significant ở nhóm kia” không phải kiểm định tương tác

Một ngộ nhận phổ biến:

> “B thắng ở new vì p<0,05, nhưng không thắng ở returning vì p>0,05; vậy B có hiệu ứng khác nhau giữa hai nhóm.”

**Sai logic.** Hai phát biểu “một p dưới ngưỡng” và “một p trên ngưỡng” **không chứng minh sự khác biệt giữa hai effect sizes**.

### 15.1. Ví dụ B: kết luận từ hai p riêng có thể gây hiểu nhầm

Trong phân khúc new:

\[
\widehat\Delta_{B-A,\mathrm{new}}
=13{,}5\%-10\%=+3{,}5\text{ đ.%}.
\]

Kiểm định z hai phía riêng cho B vs A trong new có `p\approx0,0151`.

Trong returning:

\[
\widehat\Delta_{B-A,\mathrm{returning}}
=32{,}5\%-30\%=+2{,}5\text{ đ.%},
\]

với p hai phía riêng khoảng **0,23**. Nhưng chênh giữa hai hiệu số:

\[
\widehat\delta_B
=2{,}5-3{,}5
=\textbf{−1,0 điểm phần trăm}.
\]

Một kiểm định tương tác trên **thang hiệu số xác suất** với các ô độc lập trong ví dụ cho `p\approx0,69`. Ta **không có căn cứ** nói hiệu ứng B thật sự khác giữa new và returning chỉ vì kiểm định riêng “significant/không significant”.

### 15.2. Viết giả thuyết tương tác đúng

Với một biến thể `v` so A:

\[
H_0^{\mathrm{interaction},v}:
(p_{v,\mathrm{returning}}-p_{A,\mathrm{returning}})
-(p_{v,\mathrm{new}}-p_{A,\mathrm{new}})=0.
\]

Kiểm định này trực tiếp hỏi **hai hiệu số phân khúc có khác nhau không**, khác với việc kiểm định mỗi hiệu số riêng bằng 0.

**Phải xác định thang tương tác**: trên **risk difference** như ở đây, trên log-odds của logistic hay tỷ số tương đối sẽ cho khái niệm “khác biệt hiệu ứng” không hoàn toàn giống nhau. Không đọc hệ số tương tác logistic như chênh điểm phần trăm nếu chưa quy đổi.

## 16. Ví dụ D: có dấu hiệu heterogeneity, nhưng vẫn phải kiểm soát khám phá

Ở D so A:

- `new`: `10\%-10\%=0` điểm phần trăm, p riêng **1,00**;
- `returning`: `36\%-30\%=+6` điểm phần trăm, p riêng **≈0,0043**;
- Chênh hiệu số `returning-new` là **+6 điểm phần trăm**.

Với bốn ô mỗi ô `n=1000`, sai số chuẩn gần đúng của hiệu hai risk differences, giả định hai nhóm người độc lập:

\[
SE(\widehat\delta_D)
=\sqrt{
\frac{0{,}36(0{,}64)}{1000}
+\frac{0{,}30(0{,}70)}{1000}
+\frac{0{,}10(0{,}90)}{1000}
+\frac{0{,}10(0{,}90)}{1000}
}
\approx0{,}02491.
\]

\[
z\approx\frac{0{,}06}{0{,}02491}=2{,}409,
\qquad p_{\mathrm{interaction}}\approx0{,}0160
\]

cho kiểm định hai phía **không điều chỉnh** trên thang risk difference.

**Nhưng trong bài, subgroup/interactions chưa được phân bổ alpha để công bố thắng theo kế hoạch chính.** Nếu xem cả ba tương tác B/C/D và nhiều cách cắt khác, phải tính multiplicity tương ứng trước khi biến ô D-returning thành một kết luận xác nhận. Dù tương tác có ý nghĩa sau một kế hoạch điều chỉnh nào đó, vẫn cần đánh giá **tác động riêng ở returning, tính thực dụng, độ chính xác và guardrails**, không tự mặc định nên rollout D cho toàn bộ returning.

### 16.1. Ba phân tích nên đặt cạnh nhau

| Loại câu hỏi | Thống kê | Vai trò |
| --- | --- | --- |
| Hiệu ứng chính D−A toàn bộ | **+3 đ.%**, p riêng≈0,0209 nhưng **Holm≈0,0628** | Primary **chưa xác nhận** ở FWER 5% |
| D−A riêng returning | **+6 đ.%**, p riêng≈0,0043 | **Subgroup exploratory**, phải xem family |
| Khác biệt hiệu ứng returning so new của D | **+6 đ.%**, p tương tác riêng≈0,0160 | Dấu hiệu heterogeneity, **chưa tự cấp quyền công bố** |

Nếu đội ngũ thật sự muốn đưa ra quyết định theo phân khúc, tốt nhất nên **định nghĩa policy theo phân khúc và kiểm định tương ứng trước thí nghiệm**, tính power cho interaction và phân bổ error budget; hoặc xác minh các phát hiện khám phá trong **một thử nghiệm kế tiếp**.

## 17. Sáu so sánh phân khúc: family mở rộng thế nào?

Nếu có **hai phân khúc định nghĩa trước** và **ba biến thể**, ta có thể xem sáu contrast:

\[
\{B-A,\ C-A,\ D-A\}\times\{\mathrm{new},\mathrm{returning}\}.
\]

P-value riêng theo kiểm định z hai tỷ lệ, dùng đúng `n=1000` trong mỗi ô, gần đúng:

| Phân khúc | B−A | C−A | D−A |
| --- | ---: | ---: | ---: |
| **new** | **0,0151** | **0,153** | **1,000** |
| **returning** | **0,23** | **0,63** | **0,0043** |

Nếu chỉ nhìn bảng này và khoanh ô `0,0043`, ta bỏ qua việc đã có **sáu cơ hội** để tìm một ô có p nhỏ. Nếu **định nghĩa trước** một family gồm cả sáu contrast và dùng **Holm FWER 5%**, p nhỏ nhất `0,0043` phải được so với `0,05/6≈0,00833`. Nó vượt qua bước đầu; p nhỏ tiếp theo `0,0151` phải so với `0,05/5=0,01`, **không qua**, nên quy trình dừng. Chỉ D−A trong returning được chọn **theo đúng family sáu phép thử ấy**, dưới các giả định của những kiểm định thành phần.

**Nhưng đó không phải quy tắc primary đã đăng ký trong tình huống này.** Kế hoạch bài xác định **ba contrast gộp** theo Holm là primary và subgroup là exploratory. Không thể tạo một family mới sau khi biết ô D-returning đẹp để **thay đổi tuyên bố xác nhận**. Nếu muốn dùng subgroup như một family confirmatory, cần chốt trước **mối quan hệ với primary, alpha cho từng tầng, gatekeeping và cách kiểm soát toàn bộ claims**.

### 17.1. “Một phân khúc thắng” khác “treatment có heterogeneity”

Một contrast `D-A` trong returning có thể được bác bỏ mà vẫn **không** chứng minh hiệu ứng returning lớn hơn hiệu ứng new; câu hỏi đó đòi hỏi **interaction test**. Ngược lại, interaction có thể được phát hiện dù một số contrast riêng không đạt ngưỡng; các giả thuyết khác nhau và độ bất định của chúng khác nhau.

**Đừng nhầm:** p-value trong một phân khúc, p-value kiểm tra interaction và p-value toàn bộ dân số là **ba đại lượng riêng**; không dùng kết quả có p nhỏ nhất để tuyên bố cả ba cùng đúng.

## 18. Kế hoạch gatekeeping và phân bổ alpha

Một cách kiểm soát tuyên bố theo thứ tự ưu tiên là **hierarchical testing** (*gatekeeping*):

~~~mermaid
flowchart TD
    A["Chốt primary, family, alpha=0,05 trước thử nghiệm"] --> B["Kiểm định family B−A / C−A / D−A (Holm)"]
    B --> C{"Có contrast primary đạt chuẩn?"}
    C -->|Không| D["Không công bố winner; subgroup chỉ exploratory"]
    C -->|Có| E["Xét ứng viên đạt và kiểm tra guardrails"]
    E --> F["Các giả thuyết subgroup xác nhận nếu đã phân bổ alpha / xác định gate"]
    F --> G["Quyết định rollout có điều kiện, không dựa p đơn lẻ"]
~~~

Sơ đồ là **một quy trình minh họa**, không thay quy trình kiểm định chính thức. Nếu dự kiến chỉ mở gate ở cấp **global**, thiết kế sẽ khác; các quy tắc gate và thứ tự phải được xác định **trước khi xem kết quả** để có ý nghĩa bảo toàn lỗi.

### 18.1. Hai chiến lược thường gặp

**Chiến lược A — chỉ có primary confirmatory:** kiểm soát FWER 5% cho B/C/D so A bằng Holm. Tất cả subgroup, tương tác, secondary outcomes được mô tả và tạo giả thuyết cho thí nghiệm tương lai, không công bố thắng bằng các p-value khám phá.

**Chiến lược B — có quyết định theo phân khúc từ đầu:** chia hoặc định nghĩa thủ tục kiểm định cho primary và một số interaction/subgroup đã đăng ký, dùng gatekeeping hoặc phương pháp kiểm soát toàn cục có bảo đảm, tính cỡ mẫu tương ứng. Không được tự ý **đòi cả primary và sáu subgroup cùng FWER 5% riêng biệt** rồi giả vờ xác suất có bất kỳ kết luận sai trong toàn báo cáo vẫn ≤5%.

Nếu có nhiều họ giả thuyết, cần biết **error criterion muốn kiểm soát trên phạm vi nào**. FWER từng family **không tự** đồng nghĩa FWER cho **hợp tất cả family**.

## 19. Winner's curse và chọn biến thể lớn nhất

Khi nhiều biến thể được so với A, người có uplift quan sát lớn nhất thường hưởng **dao động ngẫu nhiên thuận lợi**. Nếu chọn ứng viên chỉ vì đứng đầu bảng rồi dùng đúng uplift quan sát của nó để dự báo lợi ích rollout, có rủi ro **winner's curse**: ước lượng hiệu ứng của người được chọn **bị lạc quan do chọn lọc**.

Trong ví dụ B và D cùng có uplift **+3 điểm phần trăm** khi gộp. Việc đặt D là “thắng” chỉ vì **returning tăng +6** cũng là một cách chọn theo phân khúc hậu nghiệm nếu đó không phải mục tiêu đã xác định. Hai ứng viên có điểm gộp bằng nhau vẫn có thể:

- Có chi phí khác nhau.
- Có mức rủi ro spam hoặc lỗi gửi khác nhau.
- Có tác động khác nhau trên người mới/quay lại.
- Có bất định khác nhau khi đưa sang thị trường hoặc thời điểm khác.

**Biện pháp thực tế:**

1. Chốt **đơn vị ra quyết định và tiêu chuẩn chọn winner** trước khi nhìn kết quả.
2. Xem **khoảng tin cậy và số người**, không chỉ uplift.
3. Sử dụng **shrinkage/partial pooling** có lý do nếu nhiều phân khúc nhỏ, và không coi estimate được co là miễn kiểm định.
4. Dành **một mẫu hoặc một thử nghiệm độc lập** để xác minh ứng viên được khám phá.
5. Tránh đưa chỉ số đỉnh quan sát vào business case như thể đó là tác động thật chắc chắn.

### 19.1. Không nên chọn “p nhỏ nhất” làm chuẩn kinh doanh

P-value phụ thuộc cả **hiệu số** lẫn **sai số chuẩn/cỡ mẫu**, không trực tiếp là mức lợi ích kinh doanh. Một biến thể rất nhỏ nhưng đo trên hàng triệu người có thể có p cực nhỏ; một hiệu ứng có ý nghĩa kinh doanh nhưng mẫu quá nhỏ có thể chưa đạt. Quyết định cần **ngưỡng lợi ích thực tế, uncertainty, guardrails và tính triển khai**.

## 20. Power và cỡ mẫu khi có nhiều biến thể/phân khúc

Một thử nghiệm bốn arm chia đều tổng 8.000 người chỉ có **2.000 người mỗi arm**; trong một phân khúc lại chỉ **1.000 người mỗi arm**. Khi tăng số nhánh nhưng giữ tổng traffic, cỡ mẫu của từng contrast thường giảm. Điều chỉnh multiplicity còn làm **ngưỡng bác bỏ khắt khe hơn**.

Với hiệu số mục tiêu `\Delta=0,03` (3 điểm phần trăm), tỷ lệ nền gần `p=0,20`, power mục tiêu 80%, một công thức **xấp xỉ để hình dung** cho hai nhóm độc lập cân bằng là:

\[
n_{\mathrm{mỗi\ nhóm}}
\approx\frac{2p(1-p)
\left(z_{1-\alpha^\*/2}+z_{1-\beta}\right)^2}{\Delta^2},
\]

trong đó `\beta=0,20` và nếu dùng mức Bonferroni minh họa cho ba contrast thì `\alpha^\*=0,05/3`.

Lấy `z_{1-\alpha^\*/2}\approx2,394`, `z_{1-\beta}\approx0,842`:

\[
n_{\mathrm{mỗi\ nhóm}}
\approx
\frac{2(0{,}20)(0{,}80)(2{,}394+0{,}842)^2}{0{,}03^2}
\approx\textbf{3.700–3.800 người/arm}.
\]

Đây là **công thức trực giác**, không phải bản thiết kế power chính thức cho multi-arm dùng chung control, phân tầng, điều kiện stopping hay tỷ lệ khác nhau giữa arm. Khi làm thật cần tính bằng phương pháp mô phỏng hoặc power analysis phù hợp với **Holm/gatekeeping, số arm, phân bổ traffic, base rate, mục tiêu CI và outcome/cluster**.

### 20.1. Interaction thường cần nhiều mẫu hơn

Để kiểm tra một hiệu số **khác giữa hai phân khúc**, ta ước lượng **hiệu của hai hiệu số**, nên bất định thường gồm đóng góp của **bốn ô người dùng**. Một phân khúc có ít traffic không được “cứu” chỉ bằng cách thấy p-value nhỏ bất ngờ. Nếu policy phụ thuộc interaction, phải **thiết kế power cho interaction**, không chỉ cho effect gộp.

### 20.2. Không dùng “observed power” để biện hộ hậu nghiệm

Sau khi đã có p-value, một phép tính power cắm **effect quan sát** vào công thức có thể chủ yếu lặp lại thông tin của p-value và không giải quyết câu hỏi “hiệu ứng thật lớn thế nào?”. Hữu ích hơn là **CI, MDE đã định trước, cỡ mẫu thực tế, tỷ lệ baseline và kế hoạch thí nghiệm tiếp theo**.

## 21. Multiple looks: vừa nhiều arm vừa xem kết quả liên tục

Multiple testing do **nhiều hypotheses** và optional stopping do **nhiều lần nhìn dữ liệu** là hai nguồn sai lệch khác nhau nhưng có thể xảy ra cùng lúc:

- Ba biến thể B/C/D so A ở mỗi lần xem.
- Nhiều phân khúc `new/returning/device/market`.
- Xem dashboard mỗi ngày và **dừng khi p lần đầu dưới 0,05**.
- Thay cửa sổ outcome từ 7 ngày sang 3 ngày khi thấy kết quả đẹp.

**Điều chỉnh Holm một lần cho ba arm tại thời điểm cuối không tự sửa được việc dừng sớm tùy tiện sau nhiều lần xem p-value.**

### 21.1. Phương pháp cho thí nghiệm có kiểm tra giữa chừng

Nếu cần dừng sớm vì hiệu quả hoặc an toàn, hãy định trước một phương án:

- **Group-sequential testing**, các kỳ xem được định trước và phân bổ `\alpha` (*alpha spending*).
- **Always-valid p-values / e-values / confidence sequences** nếu sử dụng một quy trình sequential phù hợp.
- **Quy tắc multi-arm multi-stage** có kiểm soát family-wise error nếu loại arm không hiệu quả và tiếp tục arm khác.
- **Giám sát guardrail an toàn** với quy tắc ra quyết định riêng, không giả vờ không có interim looks.

**Thí nghiệm multi-armed bandit** nhằm tối ưu phân bổ phần thưởng khi học có thể rất phù hợp với một số mục tiêu, nhưng tính suy luận/CI/p-value sau điều chỉnh thích nghi khác A/B phân bổ cố định. Không áp z-test thông thường một cách máy móc khi xác suất gán thay đổi dựa trên outcome.

### 21.2. Vì sao “đọc thôi, không quyết định” vẫn cần kỷ luật?

Nếu người phân tích thật sự **không quyết định dừng, đổi mẫu, đổi metric hoặc chọn báo cáo** dựa trên màn hình interim, một phân tích cuối theo kế hoạch có thể vẫn đúng. Nhưng nếu dashboard dẫn tới các hành động ấy, việc gọi đó là “chỉ theo dõi” không làm optional stopping biến mất. Cần ghi lịch xem dữ liệu và quyết định thiết kế.

## 22. Sample ratio mismatch, missing outcome và chất lượng phân nhóm

Không một phương pháp multiplicity nào cứu được một thử nghiệm bị sai **assignment, exposure, đơn vị hoặc outcome**.

| Rủi ro | Kiểm tra cụ thể | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **SRM** | So số người A/B/C/D với tỷ lệ phân bổ đã đăng ký | Có thể có lỗi bucketing/log; p-value không còn đáng tin |
| **Trùng người qua thiết bị** | Một `user_id` có nhiều arm? Một người có nhiều tài khoản? | Contamination và giả độc lập bị ảnh hưởng |
| **Thời điểm `t0`** | Assignment trước hành vi và outcome | Selection/immortal-time bias |
| **Outcome thiếu** | `COMPLETE/PENDING/UNKNOWN` và độ trễ ingestion theo arm | Điền missing thành 0 làm lệch rate |
| **Join sự kiện** | Một dòng/người sau khi tổng hợp event | Đếm quá số người ở arm có nhiều click |
| **Biến phân khúc** | Đã đo **trước assignment**? | Phân khúc hậu can thiệp có thể gây selection bias |
| **Exposure/usage** | Có crossover hoặc phiên bản chồng lấn? | ITT và as-treated có estimand khác |
| **Interference** | Một người cho thuê nhận yêu cầu từ nhiều arm, có giới hạn phản hồi? | Người này có thể ảnh hưởng kết quả người khác |
| **Metric drift** | Event “valid_contact” có đổi schema trong kỳ? | Cần hiệu chỉnh đo lường trước khi phân tích |

### 22.1. SRM có phải tự làm p-value không hợp lệ?

Một chênh lệch tỷ lệ phân nhóm có thể do ngẫu nhiên thông thường, nhưng **SRM có ý nghĩa bất thường** là một cảnh báo cần điều tra. Nếu lỗi khiến người dùng bị thiếu trong log một cách liên quan arm hoặc outcome, ước lượng có thể thiên lệch. Trước khi kết luận, cần đọc **quy tắc allocation**, kỳ áp dụng, filtering, phân tầng, dữ liệu đến trễ và tình trạng user identity.

Trong bộ ví dụ số người **2.000 mỗi arm** và **1.000 mỗi phân khúc**, nhưng đó là **dữ liệu dựng sẵn**. Không dùng cân bằng hoàn hảo để tuyên bố một hệ thống thật đã chạy đúng randomization.

### 22.2. Missingness phải được nêu theo arm và phân khúc

Một người mới tham gia hai ngày chưa đủ bảy ngày không có nghĩa `Y=0`. Nếu arm D có nhiều người thiếu outcome hơn A, việc chỉ phân tích người có outcome rồi so p-value có thể tạo kết luận sai **dù đã dùng Holm**.

Hãy chốt `data_as_of`, cửa sổ follow-up, policy về late events, và so tỷ lệ missing theo **arm × prior_segment**. Khi mất outcome không ngẫu nhiên, cần phân tích độ nhạy/bounds và không tự công bố ITT trên toàn bộ người được gán từ các complete cases.

## 23. Guardrails và nhiều outcome: “không significant” không có nghĩa “không hại”

Một biến thể có thể tăng số người gửi liên hệ nhưng cũng làm tăng **spam, yêu cầu sai, khiếu nại, latency hoặc chi phí hỗ trợ**. Cách quản lý:

- **Primary efficacy outcome:** conversion 7 ngày; family B/C/D so A được kiểm soát theo Holm.
- **Safety/guardrail metrics:** chốt các ngưỡng **mức hại chấp nhận được** và cách giám sát theo mục tiêu an toàn.
- **Secondary outcomes:** diễn giải mức độ khám phá/confirmatory đúng theo kế hoạch.
- **Ngưỡng thực dụng:** ví dụ tăng tối thiểu +2 điểm phần trăm conversion và không tăng tỷ lệ liên hệ sai quá một giới hạn được phê duyệt.

Không thấy p-value dưới 0,05 khi kiểm tra guardrail **không chứng minh biến thể an toàn**. Nếu muốn chứng minh mức hại nhỏ hơn một ngưỡng, cần thiết kế **non-inferiority/equivalence** phù hợp, cỡ mẫu, hướng kiểm định và CI tương ứng. Nếu có nhiều yêu cầu an toàn hoặc nhiều arm, phải quyết định quy tắc **đồng thời**, không chỉ khoanh ô có p lớn.

**Trong bộ dữ liệu 8.000 người, không có số liệu guardrail.** Vì vậy bài **không kết luận B/C/D an toàn hay đáng triển khai**, kể cả giả sử một kiểm định efficacy đạt ngưỡng.

## 24. Python: tạo bảng tổng hợp và kiểm tra dữ liệu

Đoạn mã sau **tự chứa**, cần `pandas`, `NumPy`, `SciPy` và `statsmodels`. Nó dùng **8 dòng tổng hợp** ở mục 3; mỗi dòng biểu diễn số người được gán độc lập và số người chuyển đổi, **không** phải tám người dùng.

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm, chi2_contingency
from statsmodels.stats.multitest import multipletests

ALPHA = 0.05
ARMS = ["A", "B", "C", "D"]

# Mỗi dòng: (phân khúc TRƯỚC t0, arm, người, chuyển đổi).
cells = [
    ("new",       "A", 1000, 100),
    ("new",       "B", 1000, 135),
    ("new",       "C", 1000, 120),
    ("new",       "D", 1000, 100),
    ("returning", "A", 1000, 300),
    ("returning", "B", 1000, 325),
    ("returning", "C", 1000, 310),
    ("returning", "D", 1000, 360),
]
df = pd.DataFrame(
    cells, columns=["prior_segment", "arm", "n_users", "converted"]
)

# 1) Kiểm tra không thiếu/nhân bản ô; số liệu tổng hợp hợp lệ.
assert len(df) == 8
assert not df[["prior_segment", "arm"]].duplicated().any()
assert set(df["arm"]) == set(ARMS)
assert set(df["prior_segment"]) == {"new", "returning"}
assert df[["n_users", "converted"]].notna().all().all()
assert df["n_users"].eq(1000).all()
assert df["converted"].ge(0).all()
assert df["converted"].le(df["n_users"]).all()
assert df["n_users"].sum() == 8000
assert df["converted"].sum() == 1750

# 2) Tổng theo ARM (primary phân theo assignment).
overall = (
    df.groupby("arm")[["n_users", "converted"]]
      .sum()
      .reindex(ARMS)
)
overall["rate"] = overall["converted"]/overall["n_users"]
assert overall["n_users"].tolist() == [2000, 2000, 2000, 2000]
assert overall["converted"].tolist() == [400, 460, 430, 460]
assert np.allclose(overall["rate"].to_numpy(),
                   [0.20, 0.23, 0.215, 0.23])
print("ASSIGNMENT-BASED ARM SUMMARY")
print(overall.to_string())

# 3) Kiểm định z hai tỷ lệ hai phía, dùng pooled SE dưới H0.
def two_proportion_z_pvalue(s_t, n_t, s_c, n_c):
    p_t = s_t/n_t
    p_c = s_c/n_c
    p_pool = (s_t+s_c)/(n_t+n_c)
    se0 = np.sqrt(
        p_pool*(1-p_pool)*(1/n_t + 1/n_c)
    )
    if se0 == 0:
        raise ValueError("SE0=0; kiểm tra dữ liệu và chọn test phù hợp")
    z = (p_t-p_c)/se0
    return float(2*norm.sf(abs(z)))

control = overall.loc["A"]
comparison_rows = []
for arm in ["B", "C", "D"]:
    row = overall.loc[arm]
    pval = two_proportion_z_pvalue(
        int(row["converted"]), int(row["n_users"]),
        int(control["converted"]), int(control["n_users"])
    )
    effect = float(row["rate"]-control["rate"])
    se_unpooled = float(np.sqrt(
        row["rate"]*(1-row["rate"])/row["n_users"]
        + control["rate"]*(1-control["rate"])/control["n_users"]
    ))
    comparison_rows.append({
        "comparison": f"{arm}-A",
        "arm": arm,
        "effect_pp": effect*100,
        "p_unadjusted": pval,
        "se_unpooled": se_unpooled,
    })

comparisons = pd.DataFrame(comparison_rows)
assert np.allclose(comparisons["effect_pp"], [3, 1.5, 3])
assert np.allclose(
    comparisons["p_unadjusted"].to_numpy(),
    [0.02093, 0.24211, 0.02093], atol=0.0002
)
~~~

### 24.1. Tại sao dùng `n_users`, không dùng `COUNT(event)`?

Một người có thể gửi năm liên hệ, nhưng primary outcome là **có ≥1 liên hệ hợp lệ trong bảy ngày**. Tử số đếm **người chuyển đổi**, mẫu số đếm **người được gán**. Nếu tính số event chia số event, đại lượng sẽ không còn là xác suất chuyển đổi theo người của ITT.

Mã tổng hợp trong bài có thể kiểm tra **số học**, nhưng không tự xác minh dữ liệu thực được phân ngẫu nhiên, đủ 7 ngày hoặc không có interference. Khi làm trên user-level data, phải đối soát một `user_id` chỉ có một arm/segment trong cohort.

## 25. Python: Holm, BH, Bonferroni CI và kiểm định chung

Chạy tiếp sau mục 24. Các phép điều chỉnh được áp lên **đúng ba p-value primary**, không bỏ C vì p lớn và không thêm subgroup sau khi nhìn kết quả.

~~~python
# 1) Điều chỉnh p cho một FAMILY PRIMARY gồm B-A, C-A, D-A.
pvals = comparisons["p_unadjusted"].to_numpy()
m = len(pvals)
assert m == 3

holm_reject, holm_adj, _, _ = multipletests(
    pvals, alpha=ALPHA, method="holm"
)
bh_reject, bh_adj, _, _ = multipletests(
    pvals, alpha=ALPHA, method="fdr_bh"
)
bonf_adj = np.minimum(1.0, m*pvals)

comparisons["p_holm"] = holm_adj
comparisons["p_bh"] = bh_adj
comparisons["p_bonferroni"] = bonf_adj
comparisons["holm_reject_5pct"] = holm_reject
comparisons["bh_reject_5pct"] = bh_reject

assert not holm_reject.any()            # Không có winner theo FWER.
assert bh_reject.tolist() == [True, False, True]
assert np.allclose(
    comparisons["p_holm"], [0.06279, 0.24211, 0.06279],
    atol=0.0003
)
assert np.allclose(
    comparisons["p_bh"], [0.03140, 0.24211, 0.03140],
    atol=0.0003
)

# 2) Khoảng Wald 95% riêng lẻ và Bonferroni đồng thời.
z_regular = norm.ppf(1-ALPHA/2)
z_simultaneous = norm.ppf(1-ALPHA/(2*m))
comparisons["ci95_low_pp"] = (
    comparisons["effect_pp"]
    - 100*z_regular*comparisons["se_unpooled"]
)
comparisons["ci95_high_pp"] = (
    comparisons["effect_pp"]
    + 100*z_regular*comparisons["se_unpooled"]
)
comparisons["bonf_ci_low_pp"] = (
    comparisons["effect_pp"]
    - 100*z_simultaneous*comparisons["se_unpooled"]
)
comparisons["bonf_ci_high_pp"] = (
    comparisons["effect_pp"]
    + 100*z_simultaneous*comparisons["se_unpooled"]
)

assert np.all(
    comparisons["bonf_ci_low_pp"].to_numpy() < 0
)
assert np.all(
    comparisons["bonf_ci_high_pp"].to_numpy() > 0
)
print("\nMULTIPLE COMPARISONS")
print(comparisons.round(4).to_string(index=False))

# 3) Kiểm định chung 4 arms x (converted, not converted).
arm_by_outcome = np.column_stack([
    overall["converted"].to_numpy(),
    (overall["n_users"]-overall["converted"]).to_numpy()
])
chi2, p_global, df_global, expected = chi2_contingency(
    arm_by_outcome, correction=False
)
assert df_global == 3
assert np.isclose(chi2, 7.24114, atol=0.0001)
assert 0.064 < p_global < 0.066
print("\nOMNIBUS Pearson chi-square")
print({
    "chi2": chi2,
    "df": df_global,
    "p_value": p_global,
})

# QUY TẮC ĐÃ CHỐT trong ví dụ là HOLM FWER 5%,
# KHÔNG thay bằng BH để tự tuyên bố winner.
~~~

### 25.1. Tại sao Holm và BH khác kết luận?

Holm kiểm soát **xác suất có ít nhất một false positive** trong family primary; BH nhắm **kỳ vọng tỷ phần false discoveries** dưới giả định phù hợp. Vì vậy p Holm B/D **≈0,0628** còn p BH B/D **≈0,0314**. Đây là **hai lựa chọn thống kê khác nhau**, không phải thư viện Python có lỗi.

### 25.2. Thế nào là “CI đồng thời”?

Ba khoảng Bonferroni 98,333% riêng lẻ được xây để **xét cùng lúc** ba hiệu số với xác suất bao phủ đồng thời mục tiêu **ít nhất 95% gần đúng**. Chúng không khẳng định có 95% xác suất hậu nghiệm “tác động thật nằm trong khoảng” nếu không có mô hình Bayesian; đây là cách đánh giá độ bao phủ trong lặp mẫu của thủ tục.

## 26. Python: phân khúc và kiểm định khác biệt hiệu ứng

Chạy tiếp sau mục 24. **Không dùng việc một p riêng đạt, p khác không đạt để kết luận hai phân khúc có effect khác nhau.** Mã kiểm tra **interaction trực tiếp trên thang risk difference**.

~~~python
# Dùng đúng các phân khúc được định nghĩa TRƯỚC assignment.
cell_rates = df.copy()
cell_rates["rate"] = (
    cell_rates["converted"]/cell_rates["n_users"]
)

def cell(segment, arm):
    chosen = cell_rates.loc[
        (cell_rates["prior_segment"] == segment)
        & (cell_rates["arm"] == arm)
    ]
    assert len(chosen) == 1
    return chosen.iloc[0]

def effect_in_segment(segment, variant):
    treated = cell(segment, variant)
    control = cell(segment, "A")
    diff = float(treated["rate"]-control["rate"])
    pval = two_proportion_z_pvalue(
        int(treated["converted"]), int(treated["n_users"]),
        int(control["converted"]), int(control["n_users"])
    )
    return diff, pval

for variant in ["B", "C", "D"]:
    eff_new, p_new = effect_in_segment("new", variant)
    eff_return, p_return = effect_in_segment("returning", variant)
    print(variant, {
        "new_effect_pp": 100*eff_new,
        "new_p_unadjusted": p_new,
        "returning_effect_pp": 100*eff_return,
        "returning_p_unadjusted": p_return,
    })

def interaction_risk_difference(variant):
    # Hiệu số ở returning TRỪ hiệu số ở new.
    ret_t = cell("returning", variant)
    ret_c = cell("returning", "A")
    new_t = cell("new", variant)
    new_c = cell("new", "A")
    diff = (
        (ret_t["rate"]-ret_c["rate"])
        - (new_t["rate"]-new_c["rate"])
    )
    # Mỗi user ở đúng một ô, dùng ước lượng SE không gộp.
    variance = sum(
        float(row["rate"]*(1-row["rate"])/row["n_users"])
        for row in [ret_t, ret_c, new_t, new_c]
    )
    se = np.sqrt(variance)
    z = float(diff/se)
    return {
        "interaction_pp": float(100*diff),
        "se_pp": float(100*se),
        "p_unadjusted": float(2*norm.sf(abs(z))),
    }

interact_B = interaction_risk_difference("B")
interact_C = interaction_risk_difference("C")
interact_D = interaction_risk_difference("D")

assert np.isclose(interact_B["interaction_pp"], -1.0)
assert np.isclose(interact_C["interaction_pp"], -1.0)
assert np.isclose(interact_D["interaction_pp"], 6.0)
assert interact_B["p_unadjusted"] > 0.65
assert interact_C["p_unadjusted"] > 0.65
assert 0.015 < interact_D["p_unadjusted"] < 0.017

print("\nINTERACTIONS, exploratory, UNADJUSTED")
print(pd.DataFrame(
    [interact_B, interact_C, interact_D],
    index=["B", "C", "D"]
).round(4))

# Chỉ để nhìn MULTIPLICITY trong family gồm 6 subgroup tests.
# Đây KHÔNG phải family primary trong kế hoạch bài.
six_rows = []
for segment in ["new", "returning"]:
    for variant in ["B", "C", "D"]:
        eff, p = effect_in_segment(segment, variant)
        six_rows.append({
            "segment": segment,
            "contrast": f"{variant}-A",
            "effect_pp": 100*eff,
            "p_unadjusted": p,
        })
subgroup_tests = pd.DataFrame(six_rows)
subgroup_tests["p_holm_if_six_are_one_family"] = (
    multipletests(
        subgroup_tests["p_unadjusted"].to_numpy(),
        method="holm"
    )[1]
)
print("\nSIX EXPLORATORY SUBGROUP CONTRASTS")
print(subgroup_tests.round(4).to_string(index=False))
~~~

### 26.1. Giới hạn của công thức SE tương tác

Phần tính này giả định các ô gồm **những người khác nhau**, không có phụ thuộc cụm, và dùng xấp xỉ chuẩn của hiệu hai risk differences. Khi randomization được phân theo cụm, có trọng số, biến nền mạnh hoặc outcome rất hiếm, cần **mô hình/SE phù hợp với thiết kế**. Nếu dùng logistic với tương tác, kiểm định tương tác trên **log-odds** không tự đồng nghĩa với kiểm định trên **điểm phần trăm**; nên mô tả dự đoán theo từng phân khúc hoặc marginal effect thích hợp.

## 27. R: tính p-value và điều chỉnh Holm/BH

Đoạn **base R tự chứa** sau dùng đúng bảng 8 ô, không phụ thuộc vào Python. `p.adjust()` thực hiện các quy tắc multiplicity trong R; `prop.test(..., correct=FALSE)` minh họa kiểm định hai tỷ lệ khi điều kiện xấp xỉ phù hợp.

~~~r
cells <- data.frame(
  prior_segment = c(
    rep("new", 4), rep("returning", 4)
  ),
  arm = rep(c("A", "B", "C", "D"), times = 2),
  n = rep(1000L, 8),
  converted = c(
    100L, 135L, 120L, 100L,
    300L, 325L, 310L, 360L
  )
)
stopifnot(
  nrow(cells) == 8L,
  sum(cells$n) == 8000L,
  sum(cells$converted) == 1750L,
  !anyDuplicated(cells[c("prior_segment", "arm")])
)

# ITT tổng theo arm.
overall <- aggregate(
  cbind(n, converted) ~ arm, data = cells, FUN = sum
)
overall <- overall[match(c("A", "B", "C", "D"), overall$arm), ]
overall$rate <- overall$converted / overall$n
stopifnot(
  identical(as.character(overall$arm), c("A", "B", "C", "D")),
  isTRUE(all.equal(overall$rate,
                   c(0.20, 0.23, 0.215, 0.23)))
)
print(overall)

# Một so sánh hai tỷ lệ hai phía, tắt Yates correction.
p_two <- function(success_t, n_t, success_c, n_c) {
  prop.test(
    x = c(success_t, success_c),
    n = c(n_t, n_c),
    alternative = "two.sided",
    correct = FALSE
  )$p.value
}

p_primary <- vapply(c("B", "C", "D"), function(arm_name) {
  t <- overall[overall$arm == arm_name, ]
  a <- overall[overall$arm == "A", ]
  p_two(t$converted, t$n, a$converted, a$n)
}, numeric(1))

primary <- data.frame(
  comparison = c("B-A", "C-A", "D-A"),
  effect_pp = 100*(overall$rate[2:4]-overall$rate[1]),
  p_unadjusted = unname(p_primary),
  p_holm = p.adjust(p_primary, method = "holm"),
  p_bh = p.adjust(p_primary, method = "BH"),
  p_bonferroni = p.adjust(p_primary, method = "bonferroni")
)
print(primary)

stopifnot(
  isTRUE(all.equal(primary$effect_pp, c(3, 1.5, 3))),
  all(primary$p_holm > 0.05),
  primary$p_bh[1] < 0.05,
  primary$p_bh[2] > 0.05,
  primary$p_bh[3] < 0.05,
  all(abs(primary$p_holm[c(1,3)]-0.0628) < 0.001)
)

# Omnibus test trên bảng có/không theo cả 4 arm.
outcome_matrix <- cbind(
  converted = overall$converted,
  not_converted = overall$n-overall$converted
)
rownames(outcome_matrix) <- overall$arm
omnibus <- chisq.test(outcome_matrix, correct = FALSE)
print(omnibus)
stopifnot(
  abs(unname(omnibus$statistic)-7.24114) < 0.001,
  omnibus$p.value > 0.064,
  omnibus$p.value < 0.066
)

# Bằng chứng riêng lẻ về một subgroup KHÔNG thay primary.
get_rate <- function(segment, arm_name) {
  x <- cells[
    cells$prior_segment == segment & cells$arm == arm_name,
  ]
  stopifnot(nrow(x) == 1L)
  x$converted/x$n
}

effect_D_new <- get_rate("new", "D")-get_rate("new", "A")
effect_D_ret <- (
  get_rate("returning", "D")-get_rate("returning", "A")
)
interaction_D <- effect_D_ret-effect_D_new
stopifnot(
  isTRUE(all.equal(effect_D_new, 0)),
  isTRUE(all.equal(effect_D_ret, 0.06)),
  isTRUE(all.equal(interaction_D, 0.06))
)
cat("D interaction on risk difference scale (pp):",
    100*interaction_D, "\n")
~~~

### 27.1. Đọc output R đúng quy tắc

`p.adjust(..., method="holm")` và `p.adjust(..., method="BH")` sẽ cho **hai tập kết luận khác nhau** ở ví dụ này. Không thay `method` dựa trên việc tập nào giúp biến thể mong muốn được báo “thắng”. Với kết quả primary đã chốt Holm, không có contrast đạt FWER 5%.

## 28. SQL: dựng cohort theo assignment và báo đúng mẫu số

Khi phân tích một thử nghiệm thật, bảng log thường ở grain **nhiều event/người**, trong khi A/B được gán ở grain **người**. Dưới đây là **mẫu SQL PostgreSQL cho schema giả định**, không khẳng định có sẵn bảng này:

- `experiment_assignments(user_id, assigned_arm, assignment_time, eligible_pre_assignment, prior_segment_pre)`: **một assignment/người**;
- `valid_contact_events(user_id, event_time, event_is_valid)`: nhiều event/người;
- `followup_quality(user_id, outcome_logging_complete, data_as_of)`: trạng thái đủ outcome 7 ngày, **một dòng/người**.

~~~sql
-- PostgreSQL: giữ mọi người được gán, tạo cờ outcome ở grain user.
-- Cần kiểm tra khóa/độ trễ dữ liệu theo chính sách thực trước khi chạy.
WITH eligible AS (
  SELECT
    a.user_id,
    a.assigned_arm,
    a.assignment_time,
    a.prior_segment_pre
  FROM experiment_assignments AS a
  WHERE a.eligible_pre_assignment = TRUE
    AND a.assigned_arm IN ('A', 'B', 'C', 'D')
),
event_by_user AS (
  SELECT
    a.user_id,
    MAX(
      CASE WHEN e.event_is_valid = TRUE
        AND e.event_time >= a.assignment_time
        AND e.event_time < a.assignment_time + INTERVAL '7 days'
      THEN 1 ELSE 0 END
    ) AS seen_conversion
  FROM eligible AS a
  LEFT JOIN valid_contact_events AS e
    ON a.user_id = e.user_id
  GROUP BY a.user_id
),
one_row_per_user AS (
  SELECT
    a.user_id,
    a.assigned_arm,
    a.prior_segment_pre,
    CASE
      WHEN f.outcome_logging_complete IS TRUE
        AND f.data_as_of IS NOT NULL
        AND f.data_as_of >= a.assignment_time + INTERVAL '7 days'
      THEN ev.seen_conversion
      ELSE NULL
    END AS converted_7d
  FROM eligible AS a
  LEFT JOIN event_by_user AS ev ON a.user_id = ev.user_id
  LEFT JOIN followup_quality AS f ON a.user_id = f.user_id
)
SELECT
  assigned_arm,
  prior_segment_pre,
  COUNT(*) AS n_assigned,
  COUNT(converted_7d) AS n_known_outcome,
  COUNT(*) - COUNT(converted_7d) AS n_unknown_outcome,
  SUM(CASE WHEN converted_7d = 1 THEN 1 ELSE 0 END)
    AS n_known_converted
FROM one_row_per_user
GROUP BY assigned_arm, prior_segment_pre
ORDER BY prior_segment_pre, assigned_arm;
~~~

### 28.1. Trước khi lấy kết quả SQL vào bảng kiểm định

1. Kiểm tra **`user_id` duy nhất** trong eligible; nếu một người được assign nhiều lần, phải có quy tắc một assignment được định nghĩa trước.
2. Kiểm tra **`followup_quality` chỉ một dòng/user**, tránh nhân bản qua JOIN.
3. Đối soát `assigned_arm` trên **toàn bộ cohort**, không lọc thành những người có event rồi mới tính mẫu số.
4. Đảm bảo `prior_segment_pre` thực sự là **biến tiền can thiệp**, không phải hành vi trong bảy ngày sau assignment.
5. Phân biệt `converted_7d=0` có log đủ với `NULL` outcome thiếu/chưa đủ ngày.
6. Chỉ chạy phép tính kiểu `converted/n_assigned` khi outcome **đầy đủ hoặc đã có kế hoạch xử lý missing chính thức**; không tự lấy `n_known_converted/n_assigned` rồi gọi là ITT nếu còn missing.
7. Kiểm tra `data_as_of` cố định và ingestion latency; nếu chạy báo cáo lịch sử, nên dùng snapshot và tham số thời gian tái lập.
8. Không dùng `COUNT(*)` từ `valid_contact_events` làm cỡ mẫu; một người có thể gửi nhiều liên hệ.

**SQL không thực hiện kiểm định Holm/BH trong mẫu này.** Nó cung cấp bảng **đúng grain và định nghĩa** để Python hoặc R tính các contrast và correction đã chốt.

## 29. Mẫu báo cáo cho người ra quyết định

Một báo cáo A/B đa biến thể nên có ít nhất ba lớp thông tin:

### 29.1. Kết quả primary đã điều chỉnh

| Arm | Conversion 7 ngày | ITT so A | p riêng | p Holm (FWER 5%) | Tuyên bố confirmatory |
| --- | ---: | ---: | ---: | ---: | --- |
| **A** | **20,0%** | Reference | — | — | Đối chứng |
| **B** | **23,0%** | **+3,0 đ.%** | **0,0209** | **0,0628** | **Chưa xác nhận thắng** |
| **C** | **21,5%** | **+1,5 đ.%** | **0,2421** | **0,2421** | Chưa xác nhận thắng |
| **D** | **23,0%** | **+3,0 đ.%** | **0,0209** | **0,0628** | **Chưa xác nhận thắng** |

**Cỡ mẫu:** 8.000 người, 2.000 mỗi arm. **Outcome:** có ≥1 liên hệ hợp lệ trong bảy ngày kể từ assignment. **Family:** B−A, C−A, D−A. **Phương pháp:** z-test hai tỷ lệ hai phía, Holm FWER 5%. **Độ bất định:** báo thêm CI đồng thời ở mục 12.

### 29.2. Phân khúc và robustness là phần riêng

| Nội dung | Phát hiện mô tả | Trạng thái |
| --- | --- | --- |
| B hiệu ứng new/returning | **+3,5 / +2,5 đ.%** | **Exploratory**; khác biệt hiệu ứng ≈−1 đ.% |
| D hiệu ứng new/returning | **0 / +6 đ.%** | **Exploratory**; tương tác chưa điều chỉnh p≈0,016 |
| Global four-arm test | p≈**0,0646** | Không bác bỏ ở 5% |
| BH cho ba primary p | B/D có p BH≈**0,0314** | **FDR** khác **FWER**; không thay kế hoạch Holm |
| Guardrails | **Chưa có dữ liệu** | **Chưa thể kết luận an toàn** |

### 29.3. Đoạn kết luận mẫu

> “Trên **8.000 người dùng giả định** được gán ngẫu nhiên vào bốn arm, tỷ lệ gửi ít nhất một liên hệ hợp lệ trong bảy ngày là **20,0% ở A**, **23,0% ở B**, **21,5% ở C** và **23,0% ở D**. Các hiệu số ITT so A lần lượt là **+3,0**, **+1,5** và **+3,0 điểm phần trăm**. P-value riêng cho B và D khoảng **0,0209**, nhưng sau khi điều chỉnh **Holm cho ba so sánh primary ở FWER 5%**, p điều chỉnh khoảng **0,0628**, nên **chưa có biến thể nào được xác nhận thắng** theo kế hoạch. Phân khúc returning có tín hiệu D−A khoảng **+6 điểm phần trăm**, song đây là phân tích khám phá, cần đánh giá interaction/multiplicity và xác minh độc lập trước khi công bố chính sách theo phân khúc. Cần bổ sung guardrails, kiểm tra tính hợp lệ của assignment và độ đầy đủ outcome trước khi quyết định rollout.”

**Không viết:** “B và D đã thắng vì p<0,05”, “D chắc thắng ở returning”, hoặc “BH chứng minh tỷ lệ false positive của biến thể này chỉ 3,14%”. Mỗi phát biểu ấy nhầm tiêu chuẩn kiểm định hoặc vượt quá phạm vi suy luận.

## 30. Các lỗi thường gặp và cách phòng tránh

| Lỗi | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| Xem ba p riêng <0,05 như một kiểm định duy nhất | Tăng rủi ro có false winner | Xác định family và điều chỉnh multiplicity |
| Bỏ contrast C khỏi family vì p lớn | Chọn theo outcome làm sai kế hoạch | Giữ **cả ba contrast đã định** trong adjustment |
| Gọi BH q=5% là FWER 5% | Hai error criteria khác nhau | Ghi rõ **FDR** hay **FWER** |
| Chuyển từ Holm sang BH sau khi thấy kết quả | Data-dependent method selection | Chốt trước quy tắc ra quyết định |
| So số p riêng nhưng không xét đối chứng chung | Các kiểm định tương quan | Chọn phương pháp phù hợp dependence |
| Chọn variant có uplift lớn nhất rồi dùng uplift đó dự báo | Winner's curse | CI, shrinkage hợp lý, xác minh độc lập |
| Dừng thử nghiệm ngày đầu p<0,05 | Optional stopping tăng false positive | Thiết kế sequential đúng từ đầu |
| “Significant trong new, không trong returning” → heterogeneity | Không kiểm định sự khác biệt giữa effects | Kiểm định **interaction** trực tiếp |
| Gọi returning theo số phiên sau assignment | Phân khúc hậu treatment có thể gây bias | Dùng **baseline segment trước `t0`** |
| Tạo 30 phân khúc sau khi xem dữ liệu nhưng chỉ báo 2 | Selective reporting | Ghi danh sách tất cả analyses |
| Chỉ báo p, không có effect/CI/n | Không biết mức lợi ích và bất định | Báo **điểm phần trăm, CI, n và phương pháp** |
| Gọi p>0,05 là “không có hiệu ứng” | Không bác bỏ không chứng minh bằng nhau | Xem CI, power, effect size |
| Coi guardrail không significant là “an toàn” | Thiếu power để loại trừ mức hại đáng kể | Dùng CI/non-inferiority với margin phù hợp |
| Tính conversion theo event count | Sai unit, overcount người nhiều click | Một dòng mỗi user, một cờ outcome |
| Điền người pending vào outcome=0 | Bias theo thời điểm vào mẫu | Follow-up đủ ngày và completeness |
| Không kiểm tra SRM/contamination | So sánh có thể không phản ánh assignment đúng | Audit phân nhóm, quyền truy cập, phiên bản |
| Dùng công thức power một contrast cho multi-arm/subgroup | Đánh giá thiếu cỡ mẫu | Power cho family, interaction và thiết kế |
| Báo tất cả arm “khác biệt” khi global test có p nhỏ | Global không chỉ cặp cụ thể | Contrast và multiplicity đúng |
| Xem segment chỉ vì tên trong dashboard | Không xác định family/mục tiêu trước | Pre-analysis plan, phần exploratory tách riêng |
| Phân tích nhiều metric thay primary mà không báo | Tăng researcher degrees of freedom | Metric contract, pre-registration, log quyết định |

## 31. Bài tập tự luyện

Các câu dùng **đúng bộ 8.000 người, 4 arm, 2 phân khúc** ở mục 3, trừ khi ghi rõ **tình huống độc lập**. Không cộng thêm các mẫu ví dụ SRM, sequential hoặc giả định guardrail vào dữ liệu chính. Hãy làm trước, sau đó xem đáp án.

### Bài 1 — Định nghĩa family

Đội sản phẩm muốn chọn một biến thể trong B/C/D để triển khai toàn bộ người đủ điều kiện, outcome chính là conversion 7 ngày. Hãy nêu **ba giả thuyết không** và vì sao chúng thuộc **một family primary**.

### Bài 2 — Hiệu số và phần trăm tương đối

Tính tỷ lệ chuyển đổi A/B/C/D từ bảng 8 ô. Với B−A, tính **hiệu số điểm phần trăm** và **tăng tương đối**.

### Bài 3 — Rủi ro nhiều phép thử

Nếu ba phép thử độc lập, mọi `H_0` đều đúng và từng phép thử có type I error 5%, xác suất ít nhất một false positive là bao nhiêu? Vì sao không được dùng con số đó như rủi ro chính xác của ba so sánh B/C/D trong bài?

### Bài 4 — Bonferroni

Với p riêng `(0,0209;0,2421;0,0209)` của B/C/D, tính ngưỡng Bonferroni cho family ba phép thử ở `\alpha=0,05`, p Bonferroni của từng biến thể, và quyết định.

### Bài 5 — Holm

Sắp ba p tăng dần và chạy từng bước Holm. Có biến thể nào được bác bỏ ở FWER 5% không? Tại sao p Holm của C khác p Bonferroni của C?

### Bài 6 — BH

Áp BH với `q=0,05` lên ba p riêng. Có bao nhiêu phát hiện theo BH? Vì sao điều này **không cho phép thay kết luận primary Holm**?

### Bài 7 — Khoảng đồng thời

Nếu CI Wald 95% riêng lẻ của B−A là **[+0,46; +5,54] điểm phần trăm** còn Bonferroni đồng thời là **[−0,11; +6,11]**, hãy giải thích vì sao chỉ nhìn khoảng riêng lẻ dễ công bố một người thắng sai.

### Bài 8 — Global test

Kiểm định chung bốn arm có `\chi^2\approx7,24`, `df=3`, `p\approx0,0646`. Kết luận đúng ở `\alpha=0,05` là gì? Kiểm định global có cho biết B−A khác hay không không?

### Bài 9 — Một phân khúc significant, phân khúc khác không

Ở B−A, new có hiệu số **+3,5 đ.%**, p riêng≈**0,0151**, returning **+2,5 đ.%**, p riêng≈**0,23**. Có thể tuyên bố “B có tác động khác nhau theo phân khúc” chỉ từ hai p không? Hiệu số giữa hai effect sizes là bao nhiêu?

### Bài 10 — Dị biệt hiệu ứng của D

D−A trong new là **0 đ.%**, trong returning là **+6 đ.%**. Tính tương tác returning−new. Với `SE_{\mathrm{interaction}}\approx2,491` điểm phần trăm, tính z và cho biết kiểm định đó trả lời câu hỏi nào.

### Bài 11 — Family sáu subgroup contrasts

Giả sử **trước khi thí nghiệm** ta chốt family sáu contrast B/C/D × new/returning và dùng Holm FWER 5%. P nhỏ nhất khoảng **0,0043**, p nhỏ thứ hai **0,0151**. Có phép thử nào qua Holm? Tại sao kết quả của family này **không tự thay thế kế hoạch primary** trong bài?

### Bài 12 — Cỡ mẫu và power

Nếu tổng traffic giữ nguyên 8.000 nhưng tăng từ hai lên bốn arm cân bằng, số người mỗi arm thay đổi thế nào? Vì sao cần power riêng cho tương tác new/returning nếu dự định ra quyết định theo phân khúc?

### Bài 13 — Optional stopping

Đội sản phẩm kiểm tra p-value mỗi ngày, thấy ngày thứ 4 có B−A p=0,018 nên dừng, dù không có kế hoạch dừng sớm. Chỉ dùng Holm cho B/C/D ở ngày thứ 4 có đủ bảo toàn error rate 5% không? Nêu hai phương pháp thiết kế phù hợp nếu phải xem interim.

### Bài 14 — Guardrail

Một biến thể có ITT uplift lớn nhưng kiểm tra spam với p=0,40. Có thể khẳng định biến thể **không tăng spam** không? Cần định nghĩa và tính gì để ra quyết định an toàn?

### Bài 15 — Viết quyết định cho quản lý

Viết 4–6 câu có **n**, kết quả A/B/C/D, so sánh chính có multiplicity, phát hiện phân khúc D-returning, giới hạn và đề xuất bước tiếp theo. Không công bố thắng chỉ dựa p chưa điều chỉnh.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** `H_{0,B}:p_B=p_A`; `H_{0,C}:p_C=p_A`; `H_{0,D}:p_D=p_A`. Chúng cùng là các claim **một trong ba biến thể thắng so control** trên cùng primary metric để chọn rollout, nên cần kiểm soát một family primary đã định.

**Bài 2:** A `400/2000=20\%`, B `460/2000=23\%`, C `430/2000=21,5\%`, D `460/2000=23\%`. B−A `=+3` điểm phần trăm; tăng tương đối `3/20=15\%`.

**Bài 3:** `1-(1-0,05)^3=1-0,95^3≈14,26\%`. Đây là ví dụ **phép thử độc lập**, còn B/C/D dùng **chung control A**, khiến các thống kê phụ thuộc; không áp 14,26% như xác suất sai chính xác của ví dụ.

**Bài 4:** Ngưỡng `0,05/3≈0,01667`. B và D có p≈0,0209 > ngưỡng, C p≈0,2421. P Bonferroni xấp xỉ B **0,0628**, C **0,7263**, D **0,0628**. **Không** contrast nào bác bỏ ở FWER 5%.

**Bài 5:** Thứ tự p `0,0209;0,0209;0,2421`. Bước đầu so `0,0209` với `0,01667`, không đạt nên dừng. P Holm lần lượt theo B/C/D **≈0,0628;0,2421;0,0628**. C khác p Bonferroni vì Holm điều chỉnh **theo thứ tự với tính đơn điệu**, không nhân cả ba p với 3 một cách độc lập.

**Bài 6:** BH so p đã sắp với ngưỡng `0,0167;0,0333;0,05`, tìm `k=2`, nên **B và D** được chọn ở FDR q=5% (p BH≈**0,0314**). Nhưng bài đã chọn **Holm FWER 5%** làm primary; FDR không thay thế FWER sau khi xem kết quả, đặc biệt các contrast còn phụ thuộc do control chung.

**Bài 7:** Ba CI riêng lẻ mỗi khoảng có mục tiêu phủ 95% **riêng cho contrast ấy**, không tự đảm bảo mức bao phủ đồng thời 95% khi người đọc chọn khoảng có kết quả thuận lợi. CI Bonferroni rộng hơn và **chứa 0**, nên không xác nhận B−A khác 0 theo tiêu chuẩn family đã chọn.

**Bài 8:** Không bác bỏ `H_0:p_A=p_B=p_C=p_D` ở 5%; **không chứng minh** bốn tỷ lệ giống hệt nhau. Global test không chỉ đích danh cặp B−A nào khác và không thay việc điều chỉnh các so sánh cặp.

**Bài 9:** **Không.** “Một p dưới 0,05, một p trên 0,05” không phải kiểm định của **sự khác biệt hiệu số**. Tương tác trên risk difference `=2,5-3,5=-1,0` điểm phần trăm; kiểm định trực tiếp ở ví dụ có p≈**0,69**, chưa hỗ trợ khác biệt hiệu ứng.

**Bài 10:** Tương tác D `=6-0=+6` điểm phần trăm; z `=6/2,491≈2,409`, p hai phía riêng≈**0,016**. Nó hỏi **tác động D−A có khác giữa returning và new không**, khác với “D thắng ở returning” và vẫn phải xem multiplicity/role of analysis.

**Bài 11:** P nhỏ nhất `0,0043<0,05/6≈0,00833` nên bước đầu đạt; p thứ hai `0,0151>0,05/5=0,01` nên dừng. Trong family sáu **đã chốt trước**, chỉ contrast nhỏ nhất **D−A trong returning** qua Holm. Nhưng bài này coi subgroup exploratory và primary là **ba contrast gộp**; không được thay kế hoạch hậu nghiệm hoặc tự coi toàn bộ family đều được kiểm soát 5% nếu chạy riêng hai family.

**Bài 12:** Với 8.000 người, hai arm cân bằng sẽ có **4.000/arm**, bốn arm có **2.000/arm**; trong mỗi phân khúc ở ví dụ là **1.000/arm**. Interaction là hiệu **hai** chênh lệch, cần thông tin từ bốn ô, thường cần nhiều mẫu hơn kiểm định hiệu ứng gộp.

**Bài 13:** **Không đủ**. Dừng ở ngày có p nhỏ sau nhiều lần xem khi không có kế hoạch sequential có thể làm tăng false positives; điều chỉnh Holm cho arm ở **một look** không tự kiểm soát các looks đã dùng để quyết định. Có thể pre-register **group sequential/alpha spending**, **always-valid e-values/confidence sequences** hoặc quy trình multi-arm multi-stage phù hợp.

**Bài 14:** **Không.** P=0,40 chỉ là chưa bác bỏ giả thuyết theo một kiểm định; có thể do thiếu power. Cần định nghĩa **mức tăng spam không chấp nhận được**, chọn CI/non-inferiority/equivalence hoặc quy trình an toàn thích hợp, đủ dữ liệu, và quy tắc đồng thời với primary/multiple guardrails.

**Bài 15:** Ví dụ: “Trong thử nghiệm **8.000 người giả định**, tỷ lệ chuyển đổi 7 ngày ở A/B/C/D lần lượt **20,0% / 23,0% / 21,5% / 23,0%**. B và D có hiệu số ITT **+3 điểm phần trăm** với p riêng **≈0,0209**, nhưng p **Holm≈0,0628** cho family ba so sánh, vì thế **chưa có biến thể thắng được xác nhận ở FWER 5%**. D-returning có tín hiệu **+6 điểm phần trăm**, song phân tích này mang tính khám phá và cần đánh giá tương tác, multiplicity và xác minh tiếp. Chưa có dữ liệu guardrails và bộ số liệu chỉ là minh họa. Đề xuất giữ chính sách hiện tại trong ví dụ này, kiểm toán dữ liệu và lên kế hoạch thí nghiệm đủ power theo mục tiêu kinh doanh trước khi mở rộng.”

</details>

## 32. Checklist nghiệm thu phân tích nhiều biến thể và phân khúc

- [ ] Câu hỏi kinh doanh ghi rõ **ai cần quyết định**, **điều gì là thành công**, **chi phí của false winner**.
- [ ] **Eligibility, `t0`, đơn vị randomization và outcome 7 ngày** chốt trước thí nghiệm.
- [ ] Người dùng được giữ **theo assignment ITT**, không phân lại nhóm theo click/usage.
- [ ] Bảng dữ liệu có **một dòng mỗi người** hoặc số đếm tổng hợp có đầy đủ kiểm tra grain.
- [ ] Primary metric, guardrails và secondary outcomes có **metric contract**, nguồn log và `data_as_of`.
- [ ] Đã kiểm tra **SRM, trùng ID, crossover, lỗi tracking và outcome missing** theo arm.
- [ ] Đã chốt số biến thể và **họ so sánh primary** B−A/C−A/D−A.
- [ ] Đã chọn **FWER hay FDR** dựa trên mục tiêu trước khi xem p.
- [ ] Holm/Bonferroni/BH được áp trên **đúng toàn bộ family**, không chọn bỏ p lớn.
- [ ] Đã xem **phụ thuộc do dùng chung A**, tránh giả định các phép thử độc lập.
- [ ] Báo **hiệu số điểm phần trăm, sai số chuẩn, p riêng, p điều chỉnh và khoảng tin cậy phù hợp**.
- [ ] Nếu dùng global gatekeeping, quy tắc mở gate và các bước được **định trước**.
- [ ] Phân khúc dự định phân tích được đo **trước assignment**, định nghĩa không đổi theo outcome.
- [ ] Không suy “khác biệt hiệu ứng” chỉ từ **significant ở nhóm này nhưng không ở nhóm kia**.
- [ ] Khi cần heterogeneity, kiểm định **interaction theo đúng thang effect** và xem multiplicity.
- [ ] Mọi subgroup phát sinh sau khi xem số liệu được gắn nhãn **exploratory**.
- [ ] Đã xem **winner's curse** khi chọn biến thể hoặc phân khúc có uplift cao nhất.
- [ ] Cỡ mẫu/power xét đến **nhiều arm, mức alpha và các interaction** nếu cần.
- [ ] Không dừng sớm hoặc lặp nhiều looks mà thiếu **sequential inference plan**.
- [ ] Guardrails được đánh giá theo **ngưỡng hại thực tế**, không gọi p>0,05 là an toàn.
- [ ] Có kế hoạch xác minh ứng viên khám phá trong **mẫu/thử nghiệm độc lập** khi phù hợp.
- [ ] Báo cáo phân biệt **kết quả xác nhận, tín hiệu khám phá và giới hạn khả năng suy rộng**.
- [ ] Có **data snapshot, code version, allocation version, analysis_id và phân quyền công bố winner**.

## 33. Ghi nhớ

Trong thử nghiệm có **nhiều biến thể và nhiều phân khúc**, một p-value riêng nhỏ hơn 0,05 **không tự đủ** để công bố thắng. Cần định nghĩa **family của các tuyên bố dự kiến**, chọn tiêu chuẩn rủi ro **FWER hoặc FDR** theo mục tiêu quyết định, và áp dụng nhất quán một thủ tục như **Holm, Bonferroni hoặc BH** với điều kiện phù hợp. **FWER** kiểm soát xác suất có ít nhất một false discovery trong family; **FDR** kiểm soát kỳ vọng tỷ phần false discoveries trong các phát hiện. Chúng **không tương đương**.

Với bộ **8.000 người giả định**, tỷ lệ chuyển đổi A/B/C/D là **20%/23%/21,5%/23%**. Hai biến thể B và D có p hai phía riêng khoảng **0,0209** nhưng p **Holm khoảng 0,0628** cho **ba contrast primary**, nên **không có winner được xác nhận ở FWER 5%**. Một ô D-returning với hiệu số **+6 điểm phần trăm** có thể gợi ý nghiên cứu tiếp, nhưng p trong phân khúc và p tương tác **không thay thế quyết định primary** đã chốt.

Trong **DATA_ANALYTICS**, cách làm đáng tin là **chốt câu hỏi → khóa unit/metric/time/assignment → định nghĩa family và error criterion → tính effect và uncertainty → điều chỉnh nhiều phép thử → kiểm tra interaction đúng cách → đánh giá guardrails/sequential/data QA → báo đúng phạm vi và khuyến nghị có điều kiện**. Không có phương pháp điều chỉnh nào cứu được câu hỏi sai, dữ liệu sai grain hoặc kết luận chọn lọc sau khi nhìn kết quả.
