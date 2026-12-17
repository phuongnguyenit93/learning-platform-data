# Sampling bias, nonresponse bias và giới hạn tính đại diện

> **Chương:** Xác suất và lấy mẫu  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** phân biệt thiên lệch chọn mẫu (*sampling/selection bias*) với thiên lệch không phản hồi (*nonresponse bias*); nhận diện giới hạn của khung lấy mẫu và độ phủ; tính tỷ lệ trả lời theo nhóm và chuẩn hóa bằng trọng số; đánh giá các giả định khi suy rộng từ người trả lời ra tổng thể, thay vì mặc định mẫu lớn là đại diện.

## 1. Câu hỏi kinh doanh và sai lầm thường gặp

Một doanh nghiệp gửi khảo sát mức hài lòng cho khách hàng. Trong **440 người trả lời**, có **344 người hài lòng**. Người phân tích báo:

```text
344 / 440 = 78,18% người trả lời khảo sát hài lòng.
```

Phép tính này đúng. Nhưng nhà quản lý hỏi câu **khác**: **“Bao nhiêu phần trăm trong toàn bộ khách hàng thuộc phạm vi khảo sát hài lòng?”** Nếu người có trải nghiệm tốt dễ trả lời hơn, hoặc nhóm khách hàng trung thành tham gia khảo sát nhiều hơn, **78,18% chưa chắc là tỷ lệ của tổng thể**.

Cần tách rõ bốn thứ:

1. **Tổng thể mục tiêu (*target population*):** toàn bộ đối tượng mà ta muốn đưa ra nhận định.
2. **Khung lấy mẫu (*sampling frame*):** danh sách hoặc cơ chế cho phép tiếp cận các đối tượng đó.
3. **Đối tượng được mời/chọn (*selected or invited*):** những người có cơ hội tham gia sau bước chọn mẫu.
4. **Đối tượng thực sự được quan sát (*respondents/observed sample*):** người cung cấp dữ liệu đủ để tính KPI.

Đây là bài toán **tính đại diện**: dữ liệu trả lời có mô tả đúng thành phần và hành vi của tổng thể mục tiêu không? Một phép lấy trung bình, mô hình đẹp hoặc khoảng tin cậy rất hẹp **không tự sửa được thiên lệch hệ thống** do người không được tiếp cận hay không trả lời.

## 2. Phân biệt sampling bias, nonresponse bias và sai số ngẫu nhiên

| Hiện tượng | Xuất hiện ở bước nào? | Ví dụ | Nguy cơ |
|:--|:--|:--|:--|
| **Sampling/selection bias** — thiên lệch chọn mẫu | Cách hình thành tập có cơ hội được lấy mẫu hoặc cách lựa chọn đối tượng khiến tập chọn khác tổng thể có liên quan tới KPI. | Chỉ gửi khảo sát tới khách **đang hoạt động trên ứng dụng**, bỏ khách đã rời ứng dụng. | Tỷ lệ hài lòng của nhóm đang hoạt động có thể cao hơn của toàn bộ khách. |
| **Coverage bias** — thiên lệch độ phủ | Khung lấy mẫu **không bao phủ** một phần tổng thể hoặc có đối tượng ngoài phạm vi. | Chỉ có email cho khách mua online, thiếu khách mua tại quầy. | Một số nhóm có xác suất được mời bằng 0; không thể suy rộng chỉ từ người có email. |
| **Nonresponse bias** — thiên lệch không phản hồi | Đã được chọn/mời nhưng **không cung cấp phản hồi**, và việc trả lời có quan hệ với kết quả quan tâm. | Khách hài lòng phản hồi nhanh, khách không hài lòng ít trả lời. | Tỷ lệ trên người trả lời khác tỷ lệ trên tất cả người được mời. |
| **Self-selection/voluntary-response bias** | Người tham gia tự quyết định vào khảo sát hoặc kênh quan sát. | Khảo sát tự nguyện mở qua đường link mạng xã hội. | Người có động lực mạnh, tích cực hoặc tiêu cực có thể xuất hiện nhiều hơn. |
| **Sampling variability** — sai số chọn mẫu ngẫu nhiên | Ngay cả khi chọn xác suất đúng thiết kế, mẫu hữu hạn vẫn dao động quanh tham số tổng thể. | Hai mẫu ngẫu nhiên độc lập 500 khách cho hai tỷ lệ hơi khác. | Có thể lượng hóa bằng sai số chuẩn/khoảng tin cậy **khi giả định thiết kế phù hợp**. |
| **Measurement bias** — sai lệch đo lường | Nội dung câu hỏi hoặc công cụ đo không ghi nhận đúng biến quan tâm. | Câu hỏi dẫn dắt “Bạn có hài lòng với dịch vụ tuyệt vời của chúng tôi không?”. | Cả mẫu đại diện vẫn có thể trả lời sai câu hỏi cần đo. |

**Không phản hồi không tự động tạo bias.** Nếu người trả lời và không trả lời có phân bố kết quả tương đương theo thiết kế/giả định cần thiết, ước lượng có thể vẫn hợp lệ nhưng **kém chính xác hơn** vì ít dữ liệu. Ngược lại, tỷ lệ phản hồi cao **không bảo đảm hết bias**, và tỷ lệ phản hồi thấp **không đủ để định lượng mức bias**.

Trong ví dụ chính bên dưới, **tất cả 1.000 khách thuộc tổng thể đều được mời**, nên không có bước chọn mẫu từ tổng thể trong bài toán được giả định. Sai khác phát sinh **ở bước phản hồi**. Điều này giúp phân biệt nonresponse bias với lỗi khung chọn mẫu; dữ liệu thật có thể đồng thời mắc cả hai.

## 3. Bản đồ “hành trình đi vào dữ liệu”

```mermaid
flowchart TD
    P["Tổng thể mục tiêu"] --> F{"Có trong khung lấy mẫu?"}
    F -->|"Không"| U["Không được bao phủ: coverage gap"]
    F -->|"Có"| S{"Được chọn / có cơ hội tham gia?"}
    S -->|"Không"| NS["Không được lấy mẫu"]
    S -->|"Có"| I["Được mời khảo sát"]
    I --> R{"Có phản hồi đủ dữ liệu?"}
    R -->|"Không"| NR["Không phản hồi / thiếu chỉ tiêu"]
    R -->|"Có"| O["Mẫu quan sát để tính KPI"]
```

Nếu chỉ nhìn `O`, ta dễ quên các nhóm `U`, `NS` và `NR`. Muốn nói về tổng thể `P`, phải biết cách mỗi giai đoạn đã tạo ra khác biệt giữa người được thấy và người không được thấy.

Đặt `Y=1` nếu khách hài lòng, `Y=0` nếu không. Đặt `S=1` nếu được chọn/mời, và `R=1` nếu đã cung cấp kết quả khảo sát hợp lệ. Chỉ số thực tế tính từ người trả lời là:

\[
\widehat p_{\text{respondents}} =
  \frac{\sum_{i:S_i=1,R_i=1}Y_i}
       {\sum_{i:S_i=1,R_i=1}1}.
\]

Chỉ số muốn ước lượng cho toàn bộ tổng thể là:

\[
p_{\text{population}}=
  \frac{1}{N}\sum_{i=1}^{N}Y_i.
\]

Nếu xác suất được chọn hoặc xác suất phản hồi phụ thuộc `Y` hay các đặc điểm liên quan, **hai đại lượng này không nhất thiết bằng nhau**. `Y` của người không trả lời thường **không quan sát được**, nên không thể biết trực tiếp độ lệch chỉ từ bảng khảo sát.

## 4. Ví dụ số đầy đủ: tỷ lệ hài lòng bị đẩy lên cao

**Đây là dữ liệu minh họa có chủ đích**, không phải khảo sát thực. Trong ví dụ, để kiểm chứng phép tính, ta giả sử *người biên soạn biết toàn bộ sự thật của 1.000 khách*, kể cả người không trả lời. Trong khảo sát thực, phần “hài lòng của toàn bộ tổng thể” **không có sẵn** — nếu có, thường không cần dùng khảo sát để ước lượng chỉ số đó.

Tổng thể là **1.000 khách hàng** có giao dịch trong một kỳ kinh doanh đã xác định, trong đó:

- **Khách mới:** 600 người.
- **Khách quay lại:** 400 người.
- Mỗi người được mời **một lần** theo cùng câu hỏi nhị phân về hài lòng; không có mất danh sách, sai mã khách hoặc mất kết quả do kỹ thuật ngoài nonresponse.

| Nhóm khách | Tổng số khách (`N`) | Hài lòng trong **toàn bộ nhóm** (giá trị giả định biết để đối chiếu) | Người **trả lời** (`n`) | Người hài lòng trong **mẫu trả lời** |
|:--|--:|--:|--:|--:|
| Khách mới | **600** | **240** | **120** | **72** |
| Khách quay lại | **400** | **320** | **320** | **272** |
| **Tổng** | **1.000** | **560** | **440** | **344** |

### 4.1. Tỷ lệ phản hồi khác nhau theo nhóm

| Nhóm khách | Tỷ trọng trong tổng thể | Tỷ lệ phản hồi | Tỷ trọng trong mẫu trả lời |
|:--|--:|--:|--:|
| Khách mới | `600/1.000 = 60%` | `120/600 = 20%` | `120/440 ≈ 27,27%` |
| Khách quay lại | `400/1.000 = 40%` | `320/400 = 80%` | `320/440 ≈ 72,73%` |
| **Tổng** | **100%** | **440/1.000 = 44%** | **100%** |

Mẫu phản hồi **quá nhiều khách quay lại** so với cơ cấu tổng thể (72,73% thay vì 40%). Đây là một dấu hiệu lệch cơ cấu có thể quan sát và cần điều tra. Chênh lệch này không chứng minh ngay mức lệch KPI nếu tỷ lệ hài lòng giữa nhóm tương đương, nhưng trong dữ liệu mẫu các nhóm **có tỷ lệ hài lòng khác nhau**, nên nó làm thay đổi tỷ lệ gộp.

### 4.2. Tỷ lệ hài lòng từ người trả lời so với toàn bộ tổng thể

**Tính trên 440 người trả lời:**

```text
Tỷ lệ hài lòng quan sát = 344 / 440 = 78,1818...% ≈ 78,18%.
```

**Trong toàn bộ 1.000 khách (sự thật giả định chỉ dùng để giảng dạy):**

```text
Tỷ lệ hài lòng tổng thể = 560 / 1.000 = 56,00%.
Chênh lệch quan sát − tổng thể = +22,1818... điểm phần trăm.
```

Một kết luận “**78,18% khách hàng hài lòng**” suy rộng không có điều kiện từ mẫu trả lời sang tổng thể sẽ **cao hơn sự thật giả định khoảng 22,18 điểm phần trăm**. Phát biểu đúng khi chưa sửa thiên lệch là **“78,18% trong số người trả lời khảo sát hài lòng”**.

### 4.3. Sai lệch không chỉ do số người mỗi nhóm

Hãy so **tỷ lệ hài lòng bên trong mỗi nhóm**:

| Nhóm | Tỷ lệ hài lòng **trong người trả lời** | Tỷ lệ hài lòng **toàn nhóm** (giả định biết để giảng dạy) | Chênh |
|:--|--:|--:|--:|
| Khách mới | `72/120 = 60%` | `240/600 = 40%` | **+20 điểm %** |
| Khách quay lại | `272/320 = 85%` | `320/400 = 80%` | **+5 điểm %** |

Ngay cả **trong cùng nhóm khách**, người trả lời cũng hài lòng nhiều hơn toàn bộ nhóm trong bộ dữ liệu học tập. Do đó **chỉ sửa tỷ trọng giữa hai nhóm chưa thể loại toàn bộ nonresponse bias**.

Để tự đối chiếu số liệu bị che trong ví dụ:

```text
Khách mới không trả lời = 600 − 120 = 480 người.
Trong số này giả định có 240 − 72 = 168 người hài lòng.
Tỷ lệ hài lòng ở người không trả lời mới = 168/480 = 35%.

Khách quay lại không trả lời = 400 − 320 = 80 người.
Trong số này giả định có 320 − 272 = 48 người hài lòng.
Tỷ lệ hài lòng ở người không trả lời quay lại = 48/80 = 60%.
```

**Các giá trị 168 và 48 không thể được suy ra chỉ từ dữ liệu người trả lời và số khách mỗi nhóm.** Chúng có ở đây vì bài học cho trước “sự thật tổng thể” nhằm minh họa cơ chế lệch. Với khảo sát thật, phải dùng nguồn đối soát, khảo sát bổ sung có thiết kế hoặc giả định mô hình mới tiến tới ước lượng phần này.

## 5. Chuẩn hóa tỷ trọng: sửa được phần nào?

Nếu doanh nghiệp biết đúng cơ cấu tổng thể **60% mới / 40% quay lại**, có thể chuẩn hóa (*post-stratification*) tỷ lệ hài lòng trong người trả lời về **cơ cấu đích**.

\[
\widehat p_{\text{post}}=
 \sum_{g\in\{\text{Mới, Quay lại}\}}
 \frac{N_g}{N}\widehat p_{g,\text{respondents}}.
\]

Trong đó `N_g/N` là **trọng số tổng thể**, còn `\widehat p_{g,\text{respondents}}` là tỷ lệ hài lòng **ở người trả lời trong nhóm**.

```text
Tỷ lệ sau chuẩn hóa
= 60% × 60% + 40% × 85%
= 36% + 34%
= 70%.
```

Đây là cải thiện so với tỷ lệ người trả lời gộp **78,18%** trong ví dụ, nhưng còn cao hơn **sự thật giả định 56%** tới **14 điểm phần trăm**. Phân rã chênh lệch dựa trên một bộ trọng số chuẩn cố định:

```text
Chênh do cơ cấu mẫu, theo phép chuẩn hóa này:
  78,1818...% − 70% = +8,1818... điểm phần trăm.

Chênh còn lại giữa tỷ lệ chuẩn hóa và sự thật tổng thể:
  70% − 56% = +14 điểm phần trăm.

Tổng hai phần: +8,1818... + 14 = +22,1818... điểm phần trăm.
```

Đây là **phép phân rã số học trên bộ dữ liệu minh họa**, không phải ước lượng nhân quả từ khảo sát thật. Phần 14 điểm phản ánh chênh lệch tỷ lệ hài lòng **người trả lời so với tổng thể ngay trong các nhóm**. Nếu không biết kết quả của người không trả lời, nhà phân tích **không thể tính chính xác** phần này.

### 5.1. Viết dưới dạng trọng số cho từng người trả lời

Khi tất cả người trong danh sách đều được mời một lần và biết `N_g`, trọng số điều chỉnh theo nhóm có thể lấy:

\[
w_g=\frac{N_g}{n_g}.
\]

| Nhóm | `N_g` | `n_g` | Trọng số `w_g` | Số trả lời hài lòng × trọng số |
|:--|--:|--:|--:|--:|
| Khách mới | 600 | 120 | **5,00** | `72 × 5 = 360` |
| Khách quay lại | 400 | 320 | **1,25** | `272 × 1,25 = 340` |
| **Tổng** | 1.000 | 440 | — | **700** |

Tổng trọng số cho tất cả người trả lời là `120×5 + 320×1,25 = 1.000`. Tỷ lệ có trọng số là:

```text
(72 × 5 + 272 × 1,25) / (120 × 5 + 320 × 1,25)
= 700 / 1.000
= 70%.
```

**700 là tổng số người hài lòng “tương đương theo trọng số”**, không phải 700 người hài lòng đã được quan sát. Người hài lòng thật trong 440 câu trả lời vẫn là **344**; dữ liệu giả định toàn bộ tổng thể có **560** người hài lòng.

### 5.2. Điều kiện để trọng số đáng tin

Điều chỉnh cơ cấu giúp ước lượng cho tổng thể khi:

- **Biết cơ cấu mục tiêu đúng** từ nguồn đáng tin, cùng thời điểm và cùng định nghĩa nhóm;
- **Có phản hồi trong mỗi nhóm cần ước lượng** (*positivity/overlap*), tức không có nhóm đích nào mà xác suất phản hồi thực tế bằng 0;
- **Trong mỗi nhóm dùng để điều chỉnh**, người trả lời có kết quả đại diện phù hợp cho cả nhóm sau khi điều kiện hóa trên các biến đã biết; đây là một giả định không thể tự xác nhận từ mẫu trả lời;
- Biến dùng để điều chỉnh được đo và phân loại nhất quán ở khung tổng thể lẫn mẫu phản hồi;
- Xem xét độ không chắc chắn do lấy mẫu, phản hồi không đầy đủ và do phải ước lượng trọng số.

Với dữ liệu thực, đôi khi có nhiều biến giúp giải thích phản hồi và kết quả (kênh bán, khu vực, giá trị giao dịch, mức hoạt động). Có thể dùng trọng số theo xác suất phản hồi, điều chỉnh theo biên (*raking/calibration*) hoặc các mô hình phù hợp; **thêm nhiều biến không tự loại được thiên lệch** nếu nguồn thiếu một nhóm hoặc cơ chế phản hồi còn phụ thuộc kết quả chưa quan sát.

## 6. Tại sao một mẫu lớn vẫn có thể không đại diện?

**Tính đại diện không chỉ là kích thước mẫu.** Một khảo sát có 100.000 người dùng ứng dụng hiện tại có thể rất chính xác khi mô tả **người dùng ứng dụng hiện tại**, nhưng sai khi suy rộng sang **toàn bộ khách hàng từng mua** nếu người đã bỏ ứng dụng không có cơ hội tham gia.

Với ví dụ ở mục 4, số người trả lời là **440**. Nếu chỉ tính sai số ngẫu nhiên như thể đó là **mẫu ngẫu nhiên đơn giản của toàn bộ 1.000 người**, khoảng tin cậy tạo ra có thể **quá tự tin**, vì không phản ánh quy trình phản hồi có chọn lọc và khác biệt trong từng nhóm.

### 6.1. Trọng số không tạo thêm thông tin

Khi gán trọng số 5 cho mỗi người khách mới đã trả lời, ta đang để một câu trả lời đại diện cho nhiều khách hơn; **không thực sự quan sát thêm khách nào**. Trọng số không đều còn có thể làm giảm **cỡ mẫu hiệu dụng**.

Một chỉ số mô tả độ không đều trọng số thường dùng là:

\[
n_{\text{eff,Kish}} =
 \frac{(\sum_i w_i)^2}{\sum_i w_i^2}.
\]

Trong ví dụ:

```text
Tổng trọng số = 120 × 5 + 320 × 1,25 = 1.000.
Tổng bình phương trọng số
  = 120 × 5² + 320 × 1,25²
  = 3.000 + 500
  = 3.500.

n_eff,Kish = 1.000² / 3.500 ≈ 285,71.
```

So với **440 người trả lời thật**, độ không đều trọng số tương đương một mức giảm cỡ mẫu hiệu dụng theo **công thức Kish**. Đây chỉ là **thước đo xấp xỉ do độ phân tán trọng số**, không phải cỡ mẫu đã phản hồi, không thay thế tính phương sai theo thiết kế mẫu thực tế và **không đo hoặc sửa nonresponse bias còn lại**. Nếu mẫu có phân cụm hoặc phân tầng xác suất, cần phương pháp suy luận phù hợp với thiết kế đó.

### 6.2. Cơ chế thiếu và giới hạn nhận diện

Nếu đặt `R=1` khi trả lời và `Y=1` khi hài lòng, có thể phân biệt:

- **MCAR:** xác suất trả lời không phụ thuộc cả thông tin quan sát lẫn kết quả chưa thấy, một giả định mạnh.
- **MAR có điều kiện trên biến quan sát `X`:** sau khi xét các biến `X` đủ phù hợp, phản hồi không còn phụ thuộc `Y` chưa quan sát; có thể dùng một số điều chỉnh dựa trên `X` nếu các điều kiện khác được đáp ứng.
- **MNAR:** ngay cả khi đã xét `X`, xác suất trả lời còn liên quan đến `Y` chưa quan sát hoặc cơ chế không đo được; cần dữ liệu bổ sung và phân tích độ nhạy.

Tỷ lệ phản hồi **20% so với 80%** cho thấy phản hồi **không đồng đều theo nhóm khách**. Nhưng **không chứng minh** cơ chế MAR hay MNAR chỉ bằng thống kê đó. Trong bộ dữ liệu giảng dạy, việc biết toàn bộ sự thật cho thấy người phản hồi cũng hài lòng hơn người không phản hồi **trong từng nhóm**; trong đời thực, phần không phản hồi chưa có nhãn nên ta không quan sát trực tiếp được khác biệt này.

## 7. Giới hạn có thể khẳng định khi chưa biết kết quả không phản hồi

Ở khảo sát minh họa, có `1.000 − 440 = 560` người không trả lời. Ta **thực sự quan sát 344 người hài lòng**. Nếu chỉ biết thêm rằng hài lòng là biến nhị phân, không có thông tin nào về `Y` của người không trả lời, có thể đưa ra **biên cực trị**:

```text
Giả sử cả 560 người không trả lời đều không hài lòng:
  tỷ lệ toàn bộ thấp nhất = 344 / 1.000 = 34,40%.

Giả sử cả 560 người không trả lời đều hài lòng:
  tỷ lệ toàn bộ cao nhất = (344 + 560) / 1.000 = 90,40%.
```

Khoảng **[34,40%; 90,40%]** rất rộng nhưng trung thực về **sự thiếu nhận diện** nếu không thêm giả định hoặc nguồn đối soát. Nó **không phải khoảng tin cậy 95%**. Việc người biên soạn đã chọn một “sự thật tổng thể” 56% nằm trong khoảng này chỉ minh họa rằng nhiều tổng thể khác nhau **đều tương thích với số liệu trả lời đã quan sát**.

Có thể thu hẹp bằng thông tin hợp lệ như:

- **Dữ liệu hoạt động của cả người trả lời và không trả lời**: tần suất mua, lần giao dịch gần nhất, khu vực, phương thức liên hệ, với điều kiện được phép dùng cho phân tích.
- **Khảo sát bổ sung có thiết kế** tập trung vào nhóm không phản hồi hoặc phỏng vấn nguồn để hiểu nguyên nhân.
- **Trọng số theo khung tổng thể và mô hình phản hồi** có giả định được ghi rõ.
- **Phân tích kịch bản nhạy cảm**: giả sử mức hài lòng của người không trả lời thấp hơn người trả lời theo một mức cụ thể, KPI sẽ dao động thế nào?

Không được suy từ các dữ liệu người trả lời rằng giá trị hài lòng của người không trả lời “chắc chắn” bằng trung vị, trung bình hoặc cùng tỷ lệ theo nhóm. Đó là **giả định**, không phải một phép quan sát.

## 8. Mã Python/pandas: đo lệch, điều chỉnh và đối soát

Mã này tạo một **bảng tổng hợp giả định**, không dùng dữ liệu cá nhân. Các cột `population_satisfied` chỉ tồn tại vì người học được cho **sự thật giả định**; khi áp dụng vào khảo sát thực, **không có cột đó để kiểm chứng trực tiếp** và không được tự tạo từ mẫu trả lời.

```python
import pandas as pd
from math import isclose

# Một dòng là một nhóm khách, không phải một phản hồi cá nhân.
groups = pd.DataFrame(
    [
        ("Moi", 600, 240, 120, 72),
        ("Quay_lai", 400, 320, 320, 272),
    ],
    columns=[
        "customer_group", "population_n", "population_satisfied",
        "respondents_n", "respondents_satisfied",
    ],
)

# 1. Kiểm tra đầu vào.
assert groups["customer_group"].is_unique
assert groups["population_n"].gt(0).all()
assert groups["respondents_n"].gt(0).all()
assert groups["respondents_n"].le(groups["population_n"]).all()
assert groups["respondents_satisfied"].le(groups["respondents_n"]).all()
assert groups["population_satisfied"].le(groups["population_n"]).all()
assert (groups[["population_satisfied", "respondents_satisfied"]] >= 0).all().all()

N = int(groups["population_n"].sum())
n = int(groups["respondents_n"].sum())
y_response = int(groups["respondents_satisfied"].sum())
y_population = int(groups["population_satisfied"].sum())
assert (N, n, y_response, y_population) == (1000, 440, 344, 560)

# 2. Tỷ lệ phản hồi và cơ cấu quan sát.
groups["response_rate"] = groups["respondents_n"] / groups["population_n"]
groups["population_share"] = groups["population_n"] / N
groups["respondent_share"] = groups["respondents_n"] / n
groups["respondent_satisfaction"] = (
    groups["respondents_satisfied"] / groups["respondents_n"]
)
groups["population_satisfaction"] = (
    groups["population_satisfied"] / groups["population_n"]
)

naive = y_response / n
true_population = y_population / N  # Chỉ biết trong bài tập giả định.
response_rate_total = n / N
assert isclose(naive, 344 / 440)
assert isclose(true_population, 0.56)
assert isclose(response_rate_total, 0.44)

# 3. Chuẩn hóa theo cơ cấu tổng thể (post-stratification).
poststrat = float(
    (groups["population_share"] * groups["respondent_satisfaction"]).sum()
)
assert isclose(poststrat, 0.70)

# 4. Cùng phép tính viết dưới dạng trọng số trên mỗi người phản hồi.
groups["weight"] = groups["population_n"] / groups["respondents_n"]
weighted_satisfied = (
    groups["respondents_satisfied"] * groups["weight"]
).sum()
weighted_n = (groups["respondents_n"] * groups["weight"]).sum()
weighted_rate = weighted_satisfied / weighted_n
assert isclose(weighted_satisfied, 700.0)
assert isclose(weighted_n, 1000.0)
assert isclose(weighted_rate, poststrat)

# 5. Chỉ số Kish theo mức phân tán trọng số.
sum_weight_sq = (
    groups["respondents_n"] * groups["weight"] ** 2
).sum()
n_eff_kish = weighted_n ** 2 / sum_weight_sq
assert isclose(sum_weight_sq, 3500.0)
assert isclose(n_eff_kish, 1000000 / 3500)

# 6. Chênh lệch trên dữ liệu giảng dạy đã biết sự thật.
composition_gap_pp = 100 * (naive - poststrat)
residual_gap_pp = 100 * (poststrat - true_population)
total_gap_pp = 100 * (naive - true_population)
assert isclose(composition_gap_pp + residual_gap_pp, total_gap_pp)
assert isclose(residual_gap_pp, 14.0)

print(groups[[
    "customer_group", "response_rate", "population_share",
    "respondent_share", "respondent_satisfaction", "weight"
]])
print(f"Người trả lời hài lòng: {naive:.2%}")      # 78.18%
print(f"Sau chuẩn hóa: {poststrat:.2%}")            # 70.00%
print(f"Tổng thể giả định: {true_population:.2%}")  # 56.00%
print(f"n hiệu dụng Kish: {n_eff_kish:.2f}")         # 285.71
```

**Điểm cần đọc đúng:** 70% chỉ là một **ước lượng dựa trên giả định** tỷ lệ của người phản hồi trong mỗi nhóm có thể dùng để đại diện nhóm. Trong bộ mẫu giảng dạy, giả định đó **không đúng** vì tỷ lệ hài lòng thực của nhóm mới là 40% (so với 60% ở người trả lời), và của nhóm quay lại là 80% (so với 85% ở người trả lời). **Không gọi post-stratification là phép sửa bias bảo đảm thành công**.

### 8.1. Cùng số liệu bằng R cơ bản

```r
grp <- data.frame(
  group = c("Moi", "Quay_lai"),
  N = c(600, 400),
  population_satisfied = c(240, 320),
  n = c(120, 320),
  responded_satisfied = c(72, 272)
)

grp$response_rate <- grp$n / grp$N
grp$responded_rate <- grp$responded_satisfied / grp$n
grp$weight <- grp$N / grp$n

naive <- sum(grp$responded_satisfied) / sum(grp$n)
poststrat <- sum((grp$N / sum(grp$N)) * grp$responded_rate)
truth_for_lesson <- sum(grp$population_satisfied) / sum(grp$N)
n_eff <- sum(grp$n * grp$weight)^2 /
  sum(grp$n * grp$weight^2)

stopifnot(
  abs(naive - 344/440) < 1e-12,
  abs(poststrat - 0.70) < 1e-12,
  abs(truth_for_lesson - 0.56) < 1e-12,
  abs(n_eff - 1000000/3500) < 1e-12
)
```

Hai đoạn mã chỉ tái hiện **số liệu học tập**, không thay thế phương pháp ước lượng phương sai theo thiết kế khảo sát thật hay xử lý dữ liệu nhạy cảm. Khi có thiết kế lấy mẫu xác suất nhiều tầng/nhóm, có thể cần thư viện chuyên khảo sát và trọng số thiết kế, không chỉ tính trung bình có trọng số thủ công.

## 9. Quy trình đánh giá tính đại diện trong dự án thực

### Bước 1 — Định nghĩa tổng thể và thời điểm

Viết một câu có thể kiểm tra: **“Tỷ lệ hài lòng của mọi khách mua từ 01/11 đến 30/11/2026, với mỗi khách đếm một lần.”** Xác định nhóm không thuộc tổng thể (tài khoản thử nghiệm, trùng người, giao dịch bị hủy theo quy tắc nghiệp vụ), cửa sổ phản hồi và mốc dữ liệu hoàn tất.

### Bước 2 — Kiểm tra khung lấy mẫu và độ phủ

So số người trong danh sách mời với nguồn khách đáng tin. Có nhóm chỉ mua offline, không dùng ứng dụng, thiếu email, từ chối liên hệ hoặc không đủ điều kiện pháp lý liên lạc không? **Không suy rộng sang người không có cơ hội được quan sát** nếu chưa có cơ chế bù phù hợp.

### Bước 3 — Kiểm tra phương pháp chọn mẫu

Danh sách mời là **ngẫu nhiên đơn giản**, **phân tầng**, **lấy mẫu theo cụm**, hay chỉ là người tự nhấp link khảo sát? Nếu oversample một phân khúc có chủ đích, đó **không tự là lỗi**; biết xác suất chọn, dùng đúng trọng số thiết kế và giả định phù hợp có thể cho phép suy rộng.

### Bước 4 — Theo dõi phễu khảo sát và tỷ lệ trả lời

Đếm `eligible → invited → delivered/contacted → responded → valid response`, có ghi thời điểm/số lượt nhắc. Mẫu số của tỷ lệ phản hồi phải được **định nghĩa nhất quán** theo quy ước khảo sát; không cộng người không đủ điều kiện vào cùng mẫu số mà không giải thích. Kiểm tra tỷ lệ theo nhóm, thiết bị, vùng, kênh, hành vi mua trước khảo sát và tình trạng liên hệ.

### Bước 5 — Đối soát cấu trúc của người trả lời

So phân bố trong **tổng thể/khung mời** với phân bố trong **mẫu phản hồi**. Một bảng kiểm tra có thể gồm:

| Biến quan sát trước khảo sát | Tỷ trọng tổng thể | Tỷ trọng phản hồi | Vấn đề cần hỏi |
|:--|--:|--:|:--|
| Khách mới | 60% | 27,27% | Tại sao nhóm mới trả lời ít? |
| Khách quay lại | 40% | 72,73% | Kết quả bị chi phối bởi người quen thương hiệu? |

Nếu chỉ cân bằng theo `customer_group`, vẫn có thể còn khác biệt về giá trị đơn, kênh hoặc mức hài lòng **bên trong nhóm**. Tính đại diện phải gắn với **KPI cụ thể**, không chỉ vài biến nhân khẩu học.

### Bước 6 — Ước lượng, kiểm tra độ nhạy và bất định

Nếu có dữ liệu và giả định phù hợp, xem trọng số thiết kế, điều chỉnh nonresponse, post-stratification, mô hình phản hồi hoặc thu thập bổ sung. Tính **sai số chuẩn/khoảng tin cậy theo đúng thiết kế khảo sát**, lưu ý trọng số không đều và hiệu ứng cụm. Kiểm tra kịch bản người không trả lời hài lòng thấp hơn người trả lời, xem khi nào kết luận kinh doanh đổi.

### Bước 7 — Viết kết luận có phạm vi

Tách rõ:

- **Kết quả chắc chắn quan sát được:** tỷ lệ ở người trả lời và số phản hồi theo nhóm.
- **Ước lượng dựa trên giả định:** tỷ lệ đã điều chỉnh về cơ cấu tổng thể, cùng trọng số và phương pháp.
- **Phần chưa biết:** kết quả của người không phản hồi, nhóm không được bao phủ, mức bias còn lại.
- **Khuyến nghị hành động:** sửa khung mời, tăng tiếp cận nhóm thiếu, thực hiện khảo sát bổ sung và theo dõi lại theo kỳ.

## 10. Những cách hiểu sai cần tránh

| Nhận định sai | Cách sửa |
|:--|:--|
| “Mẫu có 10.000 người nên chắc chắn đại diện.” | Số người lớn giảm một số dạng sai số ngẫu nhiên; **không tự loại selection/nonresponse bias**. |
| “Chúng ta đã mời ngẫu nhiên nên phản hồi cũng ngẫu nhiên.” | Bước được mời và bước trả lời **khác nhau**; cần kiểm tra nonresponse. |
| “Tỷ lệ phản hồi 44% nghĩa là bias chính xác 56%.” | `56%` là **tỷ lệ không phản hồi**, không phải **mức thiên lệch KPI**. |
| “Người trả lời cùng tỷ trọng giới tính với tổng thể nên đại diện mọi khía cạnh.” | Phù hợp ở một biến quan sát không chứng minh phù hợp về hài lòng hay các biến khác. |
| “Điều chỉnh theo nhóm khách xong thì 70% chắc chắn là thật.” | Còn phụ thuộc giả định về người không trả lời **trong từng nhóm**. |
| “Bỏ người không phản hồi khỏi mẫu số là chuẩn.” | Có thể đúng cho tỷ lệ **trong người trả lời**; không tự đúng cho tỷ lệ **toàn bộ khách**. |
| “Nhóm vắng hoàn toàn có thể được cứu bằng trọng số rất lớn.” | Khi xác suất chọn/quan sát bằng 0, **không có thông tin thực tế của nhóm đó** để suy rộng từ mẫu. |
| “Khoảng tin cậy 95% hẹp chứng minh kết quả đúng tổng thể.” | Khoảng tin cậy theo một mô hình có thể bỏ qua **thiên lệch hệ thống và sai mô hình**. |
| “Có thể nhập các giá trị thiếu bằng trung bình và gọi là dữ liệu thật.” | Điền khuyết là ước lượng có giả định, phải giữ cờ thiếu và báo độ bất định. |
| “Chỉ cần sửa sample bias, không cần xem chất lượng câu hỏi.” | Một mẫu đại diện vẫn có thể đo sai biến do câu hỏi dẫn dắt hoặc lỗi thu thập. |

**Về đạo đức dữ liệu:** chỉ sử dụng các đặc điểm của người không phản hồi khi có quyền và mục đích hợp lệ; không tìm cách vượt quyền truy cập, suy đoán bí mật cá nhân hoặc ép buộc người dùng trả lời để “sửa” phân bố mẫu.

## 11. Bài tập tự kiểm tra

**Tình huống độc lập** với ví dụ 1.000 khách ở mục 4: một doanh nghiệp có **1.000 người đủ điều kiện** chia thành hai nhóm theo **kênh giao dịch trước khảo sát**.

| Nhóm | Tổng thể (người) | Đã trả lời (người) | Trong số trả lời, người hài lòng |
|:--|--:|--:|--:|
| Online | **750** | **150** | **90** |
| Tại quầy | **250** | **200** | **160** |

Giả định mỗi người chỉ thuộc một nhóm, được mời đúng một lần, không có trường hợp phản hồi trùng, và biết chính xác quy mô tổng thể theo nhóm. **Không có dữ liệu về mức hài lòng của 650 người không trả lời** và không có “sự thật tổng thể” được cung cấp.

**Hãy tự làm trước khi xem đáp án:**

1. Tính tỷ lệ phản hồi của mỗi nhóm và toàn bộ. Mẫu phản hồi có đại diện về **cơ cấu kênh** hay không?
2. Tính tỷ lệ hài lòng **gộp chỉ trên người trả lời** và giải thích mẫu số.
3. Chuẩn hóa tỷ lệ hài lòng theo cơ cấu **75% Online / 25% Tại quầy**. Kết quả bao nhiêu?
4. Tính trọng số một người trả lời ở từng nhóm bằng `N_g/n_g` và kiểm tra có tạo ra cùng tỷ lệ chuẩn hóa không.
5. Có thể khẳng định tỷ lệ chuẩn hóa chính là tỷ lệ hài lòng **thật** của 1.000 người không? Cần nêu **ít nhất hai giả định/giới hạn**.
6. Giả sử kênh Tại quầy hoàn toàn không có phản hồi, việc tăng trọng số Online có khôi phục được tỷ lệ hài lòng của nhóm Tại quầy không?

### Đáp án tự đối chiếu

**1. Tỷ lệ phản hồi và cơ cấu:**

```text
Online: 150/750 = 20%.
Tại quầy: 200/250 = 80%.
Toàn bộ: (150+200)/(750+250) = 350/1.000 = 35%.

Cơ cấu tổng thể: Online 75%, Tại quầy 25%.
Cơ cấu người trả lời: Online 150/350 ≈ 42,86%;
                      Tại quầy 200/350 ≈ 57,14%.
```

Người trả lời **không phù hợp cơ cấu tổng thể theo kênh**: Tại quầy được đại diện quá nhiều trong 350 phản hồi.

**2. Tỷ lệ hài lòng của người trả lời:**

```text
(90+160)/(150+200) = 250/350 ≈ 71,43%.
```

Đây là tỷ lệ của **350 người có trả lời**, không mặc nhiên là tỷ lệ của 1.000 người.

**3. Chuẩn hóa theo cơ cấu tổng thể:**

```text
Hài lòng trong người trả lời Online = 90/150 = 60%.
Hài lòng trong người trả lời Tại quầy = 160/200 = 80%.

Tỷ lệ chuẩn hóa
= 75% × 60% + 25% × 80%
= 45% + 20%
= 65%.
```

**4. Trọng số:** Online `750/150 = 5`; Tại quầy `250/200 = 1,25`. Tổng trọng số bằng `150×5 + 200×1,25 = 1.000`. Tử số hài lòng có trọng số `90×5 + 160×1,25 = 650`, nên tỷ lệ `650/1.000 = 65%` — khớp cách chuẩn hóa.

**5. Không thể khẳng định 65% là sự thật tổng thể.** Cần giả định người trả lời đủ đại diện về hài lòng **bên trong mỗi nhóm** (hoặc có mô hình/biến bổ sung hợp lệ), cơ cấu tổng thể được đo đúng, không có nhóm thiếu hoàn toàn, kết quả khảo sát đo đúng khái niệm và khung dữ liệu có đủ đối tượng. Có thể phải khảo sát bổ sung nhóm không phản hồi và phân tích độ nhạy.

**6. Không.** Nếu Tại quầy không có ai trả lời, không có tỷ lệ hài lòng quan sát của nhóm đó để tính chuẩn hóa trực tiếp. Việc tăng trọng số Online **không tạo ra thông tin mới** cho Tại quầy. Cần lấy thêm dữ liệu hoặc đưa ra giả định ngoại suy rõ ràng, chứ không trình bày ước lượng như đã đo.

## 12. Checklist khi báo cáo kết quả từ mẫu

- [ ] Đã định nghĩa **tổng thể đích, grain, kỳ báo cáo và chỉ số cần ước lượng**.
- [ ] Đã vẽ hoặc mô tả rõ **khung lấy mẫu → được mời → đã phản hồi → phản hồi hợp lệ**.
- [ ] Đã kiểm tra **độ phủ và nhóm không có cơ hội xuất hiện trong khung**.
- [ ] Đã ghi cách chọn mẫu: ngẫu nhiên, phân tầng, theo cụm hay tự nguyện.
- [ ] Đã đo **tỷ lệ trả lời theo từng nhóm**, không chỉ một tỷ lệ tổng.
- [ ] Đã so cơ cấu người trả lời với nguồn tổng thể đáng tin.
- [ ] Nếu gán trọng số, đã ghi **nguồn trọng số, mẫu số và các giả định**.
- [ ] Đã kiểm tra nhóm có trọng số quá lớn, xác suất quan sát bằng 0 và mức giảm **cỡ mẫu hiệu dụng**.
- [ ] Đã tách **tỷ lệ ở người trả lời** khỏi **ước lượng cho tổng thể**.
- [ ] Đã nêu giới hạn nonresponse, tính đại diện, sai lệch đo lường và độ bất định.
- [ ] Đã đề xuất đối soát hoặc thu thập bổ sung nếu kết quả có thể ảnh hưởng đáng kể đến quyết định kinh doanh.

**Ghi nhớ:** Sampling bias thường liên quan cách chọn hoặc tiếp cận đối tượng; nonresponse bias liên quan việc người đã được mời **có phản hồi hay không**; và cả hai đều có thể khiến mẫu không còn đại diện cho tổng thể cần suy rộng. **Tỷ lệ phản hồi, trọng số và kích thước mẫu không phải giấy bảo đảm tính đúng đắn.** Trong DATA_ANALYTICS, kết luận có căn cứ phải ghi rõ **ai đã được quan sát, ai có thể bị bỏ sót, phép điều chỉnh dựa trên giả định nào và điều gì vẫn chưa biết** trước khi chuyển sang kiểm định giả thuyết, phân khúc, phân tích thử nghiệm hoặc dự báo bằng Python/R.
