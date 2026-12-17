# Xác suất có điều kiện, độc lập và quy tắc Bayes

## 1. Bài toán và mục tiêu học tập

Trong module **AI_MACHINE_LEARNING**, người học cần chuyển vấn đề thực tế thành bài toán **tìm kiếm, suy luận hoặc học máy**, rồi chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình, phân tích sai số và khả năng khái quát hóa. Ba khái niệm **xác suất có điều kiện**, **tính độc lập** và **quy tắc Bayes** là nền tảng khi cần suy luận từ bằng chứng không chắc chắn, lựa chọn đặc trưng và diễn giải dự đoán của mô hình.

Chẳng hạn, một hệ thống đánh dấu email “có dấu hiệu spam”. Câu hỏi cần trả lời không chỉ là “bao nhiêu email spam bị đánh dấu?” mà còn là “trong những email bị đánh dấu, bao nhiêu email thực sự là spam?”. Hai câu hỏi này sử dụng **hai xác suất có điều kiện khác nhau**. Nếu nhầm lẫn, ta có thể đánh giá quá cao độ tin cậy của hệ thống.

Sau bài này, người học có thể:

- Tính và diễn giải xác suất có điều kiện từ bảng đếm, tần suất hoặc mô hình xác suất.
- Phân biệt **độc lập**, **xung khắc** và **độc lập có điều kiện**.
- Dùng quy tắc xác suất toàn phần và Bayes để cập nhật niềm tin từ bằng chứng.
- Giải thích tác động của **tỷ lệ nền (base rate)** đến xác suất hậu nghiệm.
- Liên hệ Bayes với phân loại email, phát hiện gian lận, mô hình Naive Bayes và đánh giá mô hình trên dữ liệu chưa thấy.

## 2. Những ký hiệu phải nắm trước

**Phép thử ngẫu nhiên** là quá trình có các kết quả có thể xảy ra nhưng chưa biết chắc kết quả trước khi quan sát. **Không gian mẫu Ω** chứa các kết quả đó. Một **biến cố** là tập con của Ω.

Ký hiệu thường gặp:

| Ký hiệu | Cách đọc | Ý nghĩa |
| --- | --- | --- |
| P(A) | Xác suất A | Khả năng xảy ra biến cố A |
| A ∩ B | A và B | Cả A lẫn B cùng xảy ra |
| A ∪ B | A hoặc B | Ít nhất một trong A, B xảy ra |
| Aᶜ | Không A | Biến cố đối của A |
| P(A \| B) | Xác suất A khi biết B | Xác suất A trong phần không gian đã biết B xảy ra |
| P(A, B) | Xác suất đồng thời | Một cách viết khác của P(A ∩ B) |
| X, Y | Biến ngẫu nhiên | Có thể nhận các giá trị hoặc nhãn khác nhau |

Các quy tắc cơ bản là **0 ≤ P(A) ≤ 1**, **P(Ω) = 1**, **P(Aᶜ) = 1 − P(A)** và:

**P(A ∪ B) = P(A) + P(B) − P(A ∩ B)**.

Với một bảng dữ liệu, ta thường **ước lượng** xác suất bằng tần suất tương đối: số quan sát thỏa biến cố chia cho số quan sát thuộc nhóm đang xét. Đây là ước lượng thực nghiệm; độ tin cậy phụ thuộc cỡ mẫu, cách lấy mẫu và sự phù hợp giữa dữ liệu với môi trường triển khai.

## 3. Xác suất có điều kiện: thay đổi nhóm đang xét

### 3.1. Định nghĩa

Nếu **P(B) > 0**, xác suất của A khi **đã biết B xảy ra** là:

**P(A | B) = P(A ∩ B) / P(B)**.

Đây là cách thu hẹp không gian xét về những trường hợp thỏa B. **B chính là điều kiện**, nên mẫu số là xác suất của B. Từ định nghĩa suy ra **quy tắc nhân**:

**P(A ∩ B) = P(A | B)P(B) = P(B | A)P(A)**,

với các xác suất có điều kiện tương ứng phải được xác định.

Cần nhớ rằng **P(A | B) thường khác P(B | A)**. Hoán đổi thứ tự hai biến cố là đổi câu hỏi và đổi mẫu số; không thể hoán đổi trực tiếp.

### 3.2. Ví dụ dữ liệu email

Giả sử hệ thống có **1.000 email** được gán nhãn đúng. Đặt:

- **S**: email là spam.
- **K**: email chứa từ khóa “khuyến mãi”.

Số liệu như sau:

| Loại email | Có từ khóa K | Không có K | Tổng |
| --- | ---: | ---: | ---: |
| Spam S | 140 | 60 | 200 |
| Không spam Sᶜ | 80 | 720 | 800 |
| **Tổng** | **220** | **780** | **1.000** |

Từ bảng này:

**P(S) = 200/1.000 = 0,20**: 20% email là spam.

**P(K | S) = 140/200 = 0,70**: trong các email spam, 70% chứa từ khóa.

**P(S | K) = 140/220 ≈ 0,6364**: trong các email chứa từ khóa, khoảng 63,64% là spam.

**P(K | Sᶜ) = 80/800 = 0,10**: 10% email không spam cũng chứa từ khóa.

**P(S | Kᶜ) = 60/780 ≈ 0,0769**: trong các email không chứa từ khóa, khoảng 7,69% là spam.

Hai xác suất **P(K | S) = 70%** và **P(S | K) ≈ 63,64%** khác nhau dù đều liên quan đến 140 email ở ô giao nhau: lần lượt chia cho **200** và **220**. Mẫu số thể hiện chính xác thông tin đã biết.

> Nếu P(B) = 0, không thể dùng công thức chia P(A ∩ B) cho P(B). Với biến liên tục, việc điều kiện hóa vào một giá trị có xác suất bằng 0 cần khung xác suất có điều kiện hoặc mật độ phù hợp, không áp dụng phép chia trực tiếp một cách máy móc.

### 3.3. Cách diễn giải trong sản phẩm AI

Một bộ lọc email có thể đạt **P(đánh dấu | spam) = 0,95**, nghĩa là phát hiện được 95% email spam. Nhưng người dùng thường hỏi **P(spam | đánh dấu)** — một email đã bị đánh dấu có khả năng thực sự là spam bao nhiêu. Giá trị thứ hai còn phụ thuộc **tỷ lệ email spam trong thực tế** và **tỷ lệ đánh dấu nhầm email bình thường**.

Sự phân biệt này đặc biệt quan trọng khi hệ thống đánh giá gian lận, cảnh báo bất thường, phân loại lỗi hoặc ưu tiên xử lý sự cố hiếm gặp.

## 4. Tính độc lập: biết B có làm thay đổi xác suất A?

### 4.1. Độc lập không điều kiện

Hai biến cố A và B **độc lập** nếu:

**P(A ∩ B) = P(A)P(B)**.

Khi P(B) > 0, điều này tương đương **P(A | B) = P(A)**. Khi P(A) > 0, nó cũng tương đương **P(B | A) = P(B)**.

Về trực giác, nếu biết B xảy ra mà xác suất A **không đổi**, hai biến cố độc lập trong mô hình xác suất đang xét. Đây là một phát biểu toán học về **phân phối**, không phải khẳng định hai sự kiện “không liên quan về mặt đời sống” hoặc “không có quan hệ nhân quả”.

**Ví dụ độc lập:** Tung một đồng xu công bằng và gieo một xúc xắc công bằng, giả sử hai thao tác độc lập. A = “xu ra ngửa”, B = “xúc xắc ra 6”:

- P(A) = 1/2; P(B) = 1/6.
- P(A ∩ B) = 1/12 = (1/2)(1/6).
- Do đó A và B độc lập.

**Phản ví dụ từ email:** Với bảng ở mục 3, P(S) = 0,20 và P(S | K) ≈ 0,6364. Biết email có từ khóa làm thay đổi đáng kể xác suất spam. Vì vậy **S và K không độc lập**. Cũng có thể kiểm tra:

- P(S ∩ K) = 140/1.000 = 0,14.
- P(S)P(K) = 0,20 × 0,22 = 0,044.
- Vì **0,14 ≠ 0,044**, hai biến cố phụ thuộc.

### 4.2. Độc lập khác xung khắc

Hai biến cố **xung khắc** (loại trừ nhau) khi **A ∩ B = ∅**, tức không thể đồng thời xảy ra. Ví dụ khi gieo một xúc xắc một lần, A = “ra 1”, B = “ra 6”. Chúng xung khắc nhưng **không độc lập**, vì:

- P(A ∩ B) = 0.
- P(A)P(B) = (1/6)(1/6) = 1/36, khác 0.

Với **hai biến cố có xác suất dương**, xung khắc luôn kéo theo không độc lập. Chỉ trong trường hợp suy biến có biến cố xác suất bằng 0, hai tính chất có thể cùng đúng.

### 4.3. Độc lập có điều kiện

A và B **độc lập khi biết C** nếu:

**P(A ∩ B | C) = P(A | C)P(B | C)**, với P(C) > 0.

Ký hiệu thường dùng là **A ⟂ B | C**. Điều này có nghĩa: **sau khi đã biết C**, việc biết thêm B không giúp thay đổi xác suất A (khi các điều kiện tương ứng có xác suất dương).

Ví dụ hai đặc trưng “có từ khuyến mãi” và “có từ nhận thưởng” có thể **phụ thuộc** trong toàn bộ tập email vì cùng liên quan đến nhãn spam. Một mô hình đơn giản hóa có thể **giả định** chúng độc lập **trong từng lớp spam/không spam**, tức độc lập có điều kiện theo nhãn. Đây là giả định của **Naive Bayes**, cần được hiểu là xấp xỉ mô hình, không mặc nhiên là sự thật của dữ liệu.

Không được suy từ “A độc lập B” thành “A độc lập B khi biết C”, hoặc ngược lại. Điều kiện hóa có thể tạo ra hoặc loại bỏ sự phụ thuộc; cần kiểm tra đúng phân phối.

> Với từ ba biến cố trở lên, **độc lập từng cặp** chưa đủ để khẳng định **độc lập đồng thời**. Nếu cần tách một xác suất chung thành tích nhiều xác suất, phải có giả định độc lập phù hợp cho toàn bộ tập biến.

## 5. Xác suất toàn phần: gom các trường hợp có thể xảy ra

Giả sử **H₁, H₂, …, Hₙ** là các trường hợp **xung khắc từng đôi, bao phủ toàn bộ Ω**, và có xác suất dương. Khi đó:

**P(E) = Σᵢ P(E | Hᵢ)P(Hᵢ)**.

Với hai lớp **S** và **Sᶜ**, công thức trở thành:

**P(K) = P(K | S)P(S) + P(K | Sᶜ)P(Sᶜ)**.

Tính theo ví dụ email:

**P(K) = 0,70 × 0,20 + 0,10 × 0,80 = 0,14 + 0,08 = 0,22**.

Kết quả khớp với số liệu trực tiếp: 220/1.000 = 0,22.

Điều kiện **các Hᵢ phải tạo thành một phân hoạch** rất quan trọng. Nếu các nhóm chồng lấn nhau hoặc bỏ sót trường hợp, cộng trực tiếp sẽ đếm trùng hoặc thiếu.

## 6. Quy tắc Bayes: từ bằng chứng quay về giả thuyết

### 6.1. Công thức và ý nghĩa

Từ quy tắc nhân:

- **P(H ∩ E) = P(E | H)P(H)**.
- **P(H | E) = P(H ∩ E)/P(E)**, khi P(E) > 0.

Suy ra **quy tắc Bayes**:

**P(H | E) = [P(E | H)P(H)] / P(E)**.

Trong đó:

| Thành phần | Tên thường dùng | Diễn giải |
| --- | --- | --- |
| H | Giả thuyết | Ví dụ “email là spam” |
| E | Bằng chứng | Ví dụ “email chứa từ khuyến mãi” |
| P(H) | **Prior / xác suất tiên nghiệm** | Độ tin trước khi quan sát E |
| P(E | H) | **Likelihood / khả năng của bằng chứng** | Bằng chứng thường xuất hiện đến đâu nếu H đúng |
| P(E) | **Evidence / xác suất bằng chứng** | Độ phổ biến chung của E |
| P(H | E) | **Posterior / xác suất hậu nghiệm** | Độ tin sau khi quan sát E |

Khi chỉ có hai giả thuyết H và Hᶜ, thay **P(E)** bằng quy tắc toàn phần:

**P(H | E) = P(E | H)P(H) / [P(E | H)P(H) + P(E | Hᶜ)P(Hᶜ)]**.

Trong bài toán nhiều lớp, nếu các lớp H₁, …, Hₙ tạo thành phân hoạch:

**P(Hᵢ | E) = P(E | Hᵢ)P(Hᵢ) / Σⱼ[P(E | Hⱼ)P(Hⱼ)]**.

### 6.2. Tính Bayes từ ví dụ email

Vẫn dùng các giá trị đã nêu: **P(S) = 0,20**, **P(K | S) = 0,70**, **P(K | Sᶜ) = 0,10**.

Áp dụng Bayes:

**P(S | K) = (0,70 × 0,20) / [(0,70 × 0,20) + (0,10 × 0,80)]**

**= 0,14/0,22 = 7/11 ≈ 0,6364**.

Điều này nói rằng **trong nhóm email có từ khóa**, khoảng **63,64%** là spam, theo phân phối và giả định của ví dụ. Kết quả trùng cách đếm trực tiếp 140/220, vì Bayes và bảng tần suất là hai cách diễn đạt cùng quan hệ xác suất.

Nếu quan sát **không có từ khóa**, ta dùng biến cố **Kᶜ**:

**P(S | Kᶜ) = (0,30 × 0,20) / [(0,30 × 0,20) + (0,90 × 0,80)]**

**= 0,06/0,78 ≈ 0,0769**.

Có bằng chứng K thì xác suất spam tăng so với prior 20%; thiếu bằng chứng K thì xác suất spam giảm. Bayes là cơ chế **cập nhật niềm tin**, không phải phép “đảo điều kiện” bằng cách đổi vị trí hai biến trong công thức.

### 6.3. Hệ số khả dĩ và dạng odds

Một cách nhìn khác hữu ích khi có nhiều bằng chứng là:

**Posterior odds = Prior odds × Likelihood ratio**.

Với hai giả thuyết H và Hᶜ:

**P(H | E)/P(Hᶜ | E) = [P(H)/P(Hᶜ)] × [P(E | H)/P(E | Hᶜ)]**.

Trong ví dụ email:

- **Prior odds = 0,20/0,80 = 1/4**.
- **Likelihood ratio của K = 0,70/0,10 = 7**.
- **Posterior odds = (1/4) × 7 = 7/4**.
- Đổi odds về xác suất: **7/(7 + 4) = 7/11 ≈ 63,64%**.

Nếu có nhiều bằng chứng, chỉ được nhân các likelihood ratio đơn lẻ khi **có đủ giả định về độc lập có điều kiện**; nếu các đặc trưng tương quan, việc nhân thiếu kiểm soát có thể đếm cùng một thông tin nhiều lần.

## 7. Tỷ lệ nền thấp: vì sao cảnh báo chính xác vẫn nhiều báo động giả?

Giả sử một hệ thống đánh dấu giao dịch nghi gian lận. Các con số **giả định** trên một tập 10.000 giao dịch:

- **1%** giao dịch thực sự gian lận: 100 giao dịch.
- **Độ nhạy (sensitivity, true positive rate) = 95%**: P(+ | gian lận) = 0,95.
- **Độ đặc hiệu (specificity, true negative rate) = 90%**: P(− | không gian lận) = 0,90; do đó **P(+ | không gian lận) = 0,10**.

Ta có bảng đếm dự kiến:

| Thực tế | Hệ thống cảnh báo (+) | Không cảnh báo (−) | Tổng |
| --- | ---: | ---: | ---: |
| Gian lận | **95** (TP) | **5** (FN) | 100 |
| Không gian lận | **990** (FP) | **8.910** (TN) | 9.900 |
| **Tổng** | **1.085** | **8.915** | **10.000** |

Xác suất một giao dịch **thực sự gian lận khi đã bị cảnh báo** là:

**P(gian lận | +) = 95/1.085 ≈ 0,0876 = 8,76%**.

Tính bằng Bayes:

**P(gian lận | +) = (0,95 × 0,01) / [(0,95 × 0,01) + (0,10 × 0,99)]**

**= 0,0095/0,1085 ≈ 8,76%**.

Hệ thống phát hiện 95% giao dịch gian lận nhưng chỉ khoảng 8,76% cảnh báo là gian lận thực sự, vì gian lận **rất hiếm** và số giao dịch bình thường **rất lớn**.

Điểm này liên quan trực tiếp đến đánh giá mô hình:

- **Recall (độ thu hồi)** cho lớp gian lận: TP/(TP + FN) = 95/100 = **95%**.
- **Precision (độ chính xác của cảnh báo dương)**: TP/(TP + FP) = 95/1.085 ≈ **8,76%**.
- **False positive rate**: FP/(FP + TN) = 990/9.900 = **10%**.
- **Accuracy** tổng thể: (TP + TN)/10.000 = (95 + 8.910)/10.000 = **90,05%**.

Vì thế, một tỷ lệ accuracy hoặc recall cao **không tự động có nghĩa** mỗi cảnh báo đều đáng tin. Trong thực tế cần cân nhắc tỷ lệ nền, chi phí bỏ sót, chi phí kiểm tra nhầm và ngưỡng đưa ra cảnh báo.

## 8. Ứng dụng: bộ phân loại Naive Bayes

### 8.1. Bài toán phân loại dựa trên đặc trưng

Giả sử nhãn Y có hai lớp **spam** và **không spam**, còn dữ liệu đầu vào là các đặc trưng **X₁, X₂, …, X_d**. Ta cần dự đoán:

**P(Y = y | X₁ = x₁, …, X_d = x_d)**.

Theo Bayes, với một quan sát x cố định:

**P(Y = y | x) ∝ P(Y = y)P(x | Y = y)**.

Dấu **∝** nghĩa là “tỷ lệ với”; ta phải chuẩn hóa trên tất cả lớp để có xác suất hậu nghiệm cộng lại bằng 1.

Để tránh phải ước lượng một phân phối chung phức tạp, **Naive Bayes** đưa ra giả định các đặc trưng **độc lập có điều kiện khi biết lớp Y**:

**P(x₁, x₂, …, x_d | Y = y) = ∏ⱼ P(xⱼ | Y = y)**.

Từ đó, bộ phân loại chọn nhãn có điểm lớn nhất:

**ŷ = argmaxᵧ P(Y = y)∏ⱼ P(xⱼ | Y = y)**.

Giả định “naive” thường không đúng hoàn toàn (ví dụ hai từ trong email có thể xuất hiện cùng nhau), nhưng mô hình vẫn có thể cho kết quả hữu ích nếu biểu diễn và dữ liệu phù hợp. Việc đơn giản hóa này cần được **đánh giá thực nghiệm**, không xem là bảo đảm về độ chính xác hay độ tin cậy xác suất.

### 8.2. Ví dụ tính tay với hai đặc trưng nhị phân

Giả sử một email **có cả hai đặc trưng** X₁ = “chứa từ khuyến mãi” và X₂ = “chứa từ nhận thưởng”. Các con số sau chỉ dùng để minh họa cách tính:

| Thông tin | Spam | Không spam |
| --- | ---: | ---: |
| P(Y) | 0,50 | 0,50 |
| P(X₁ = 1 \| Y) | 0,80 | 0,20 |
| P(X₂ = 1 \| Y) | 0,60 | 0,30 |

**Giả định** X₁ và X₂ độc lập có điều kiện trong từng lớp, điểm chưa chuẩn hóa là:

- **Spam**: 0,50 × 0,80 × 0,60 = **0,24**.
- **Không spam**: 0,50 × 0,20 × 0,30 = **0,03**.

Chuẩn hóa để thành posterior:

**P(spam | X₁ = 1, X₂ = 1) ≈ 0,24/(0,24 + 0,03) = 8/9 ≈ 88,89%**.

Nếu tỷ lệ spam trong môi trường vận hành chỉ còn **10%** nhưng các likelihood trong bảng giữ nguyên, tính lại:

- Spam: 0,10 × 0,80 × 0,60 = **0,048**.
- Không spam: 0,90 × 0,20 × 0,30 = **0,054**.

Suy ra **P(spam | X₁ = 1, X₂ = 1) ≈ 0,048/0,102 ≈ 47,06%**. Cùng bằng chứng nhưng **prior khác nhau** cho posterior khác nhau. Không được lấy xác suất hậu nghiệm trên một tập dữ liệu có tỷ lệ lớp rất khác và mặc định nó áp dụng nguyên vẹn ở môi trường mới.

Nếu đặc trưng nhị phân **vắng mặt** (Xⱼ = 0), Naive Bayes kiểu Bernoulli dùng xác suất **P(Xⱼ = 0 | Y) = 1 − P(Xⱼ = 1 | Y)**; không phải lúc nào cũng chỉ nhân các xác suất của đặc trưng có mặt.

### 8.3. Mã Python minh họa Bayes hai lớp

Ví dụ sau trực tiếp tính xác suất gian lận khi nhận cảnh báo, từ prior, sensitivity và false positive rate:

~~~python
def posterior_binary(prior, likelihood_if_true, likelihood_if_false):
    if not (0 <= prior <= 1):
        raise ValueError("prior phải thuộc [0, 1]")
    if not (0 <= likelihood_if_true <= 1):
        raise ValueError("likelihood_if_true phải thuộc [0, 1]")
    if not (0 <= likelihood_if_false <= 1):
        raise ValueError("likelihood_if_false phải thuộc [0, 1]")

    numerator = likelihood_if_true * prior
    evidence = numerator + likelihood_if_false * (1 - prior)

    if evidence == 0:
        raise ValueError("Không thể điều kiện hóa khi P(bằng chứng) = 0")
    return numerator / evidence


p_fraud_given_alert = posterior_binary(
    prior=0.01,
    likelihood_if_true=0.95,   # P(cảnh báo | gian lận)
    likelihood_if_false=0.10,  # P(cảnh báo | không gian lận)
)

print(f"{p_fraud_given_alert:.4%}")  # 8.7558%
~~~

Khi triển khai Naive Bayes với nhiều đặc trưng, tích của nhiều xác suất nhỏ có thể bị **underflow**. Thực hành phổ biến là so sánh **log-prior + tổng log-likelihood** rồi chuẩn hóa theo phương pháp số học ổn định nếu cần posterior. Với ước lượng xác suất từ dữ liệu đếm có tần suất bằng 0, có thể dùng **làm trơn Laplace/additive smoothing**; kiểu làm trơn phải phù hợp với mô hình Bernoulli, Multinomial hay Categorical.

### 8.4. Bayes nằm ở đâu trong quy trình học máy?

| Bước trong quy trình | Vai trò của xác suất và Bayes |
| --- | --- |
| Xác định bài toán | Chọn biến mục tiêu, bằng chứng có thể quan sát và thời điểm dự đoán |
| Chuẩn bị dữ liệu | Đếm đúng lớp, xử lý thiếu dữ liệu, kiểm tra mất cân bằng và thiên lệch lấy mẫu |
| Xây dựng đặc trưng | Xem thông tin nào có ích; nhận diện phụ thuộc giữa các đặc trưng |
| Huấn luyện | Ước lượng P(Y) và các likelihood P(Xⱼ | Y), có thể làm trơn |
| Dự đoán | Tính điểm hoặc posterior cho từng lớp dựa trên bằng chứng hiện có |
| Đánh giá | So sánh với baseline và mô hình khác trên tập kiểm tra độc lập; xem precision, recall, log loss, calibration |
| Phân tích sai số | Tìm nhóm dễ báo động giả, phụ thuộc đặc trưng mạnh và thay đổi tỷ lệ nền khi triển khai |

**Phân loại đúng nhãn** và **dự báo xác suất tốt** là hai yêu cầu khác nhau: mô hình có thể dự đoán nhãn khá tốt nhưng xác suất báo ra quá tự tin. Nếu người dùng cần ra quyết định dựa trên ngưỡng rủi ro, nên đánh giá **calibration** (mức khớp giữa xác suất dự báo và tần suất thực tế), ngoài các chỉ số phân loại.

## 9. Ước lượng từ dữ liệu và những giả định dễ sai

Trong thực hành, những con số P(Y) và P(X | Y) phải được **ước lượng từ dữ liệu phù hợp** chứ hiếm khi biết chính xác. Ví dụ, với bảng 1.000 email, ước lượng **P(S | K) ≈ 140/220** dựa trên 220 email có từ khóa, chứ không dựa trên toàn bộ 1.000 email. Nếu chỉ có 2 email mang từ khóa, cùng một tỷ lệ đếm không chắc đáng tin như khi có 220 email.

Các điểm cần kiểm tra:

1. **Mẫu số đúng:** P(A | B) phải lấy tổng số trường hợp thuộc B làm mẫu số. Đặc biệt phân biệt *được phát hiện khi thực sự dương tính* với *thực sự dương tính khi được phát hiện*.
2. **Tính đại diện:** Một mẫu được chọn với tỷ lệ spam 50% để huấn luyện có thể khác môi trường thực tế chỉ có 1% spam. Khi áp dụng Bayes, prior phải phản ánh bối cảnh phù hợp.
3. **Phân bố thay đổi:** Từ ngữ spam, thủ đoạn gian lận, tỷ lệ lớp và hành vi người dùng có thể đổi theo thời gian. Ước lượng từ quá khứ cần được kiểm tra lại.
4. **Độc lập có điều kiện:** Hai đặc trưng tương quan mạnh có thể khiến Naive Bayes đếm lặp bằng chứng và trả posterior quá tự tin. Không suy diễn độc lập chỉ vì đã tách thành hai cột dữ liệu.
5. **Rò rỉ dữ liệu:** Không đưa thông tin chỉ xuất hiện **sau khi đã biết kết quả** vào đặc trưng dự đoán; phải tách dữ liệu huấn luyện/kiểm tra theo cách phản ánh sử dụng thực tế.
6. **Tương quan không phải nhân quả:** P(A | B) khác P(A) chỉ cho thấy quan hệ thống kê trong phân phối xét đến; chưa đủ kết luận B gây ra A.
7. **Xác suất bằng 0 hoặc 1 từ mẫu ít:** Không nên tự khẳng định điều bất khả hoặc chắc chắn tuyệt đối chỉ vì chưa quan sát ví dụ phản chứng. Cân nhắc làm trơn và đánh giá bất định.

## 10. Các lỗi nhầm lẫn thường gặp

| Phát biểu sai hoặc thiếu | Cách hiểu đúng |
| --- | --- |
| “95% trường hợp gian lận bị cảnh báo, nên 95% cảnh báo là gian lận.” | Nhầm P(+ | gian lận) với P(gian lận | +); còn phải xét tỷ lệ nền và báo động giả. |
| “Hai biến cố không thể cùng xảy ra nên độc lập.” | Xung khắc và độc lập là khác nhau; nếu cả hai xác suất dương thì xung khắc kéo theo phụ thuộc. |
| “Không có tương quan tuyến tính thì độc lập.” | Không tương quan **không đủ** để kết luận độc lập nói chung. |
| “P(A | B) bằng P(B | A).” | Chỉ có thể bằng nhau trong những trường hợp đặc biệt; kiểm tra mẫu số hoặc dùng Bayes. |
| “Một từ khóa có xác suất xuất hiện cao trong spam thì email chứa nó chắc chắn spam.” | Cần likelihood của từ khóa trong **không spam** và prior của hai lớp. |
| “Mọi đặc trưng của Naive Bayes đều độc lập.” | Mô hình **giả định độc lập có điều kiện theo lớp**, không phải độc lập vô điều kiện. |
| “Posterior 80% từ mô hình luôn là xác suất thật 80%.” | Cần kiểm tra chất lượng dữ liệu, giả định, dịch chuyển phân phối và calibration. |

## 11. Bài tập tự luyện

**Bài 1 — Đếm có điều kiện.** Một hệ thống xử lý **400 yêu cầu**, trong đó **80 yêu cầu có lỗi**. Bộ kiểm tra đánh dấu **60 yêu cầu lỗi** và **40 yêu cầu không lỗi**. Gọi L = “có lỗi”, D = “bị đánh dấu”.

a. Tính **P(D | L)** và **P(L | D)**.

b. Tính **P(L | Dᶜ)**.

c. Kiểm tra L và D có độc lập không.

**Bài 2 — Độc lập hay xung khắc?** Gieo một xúc xắc công bằng một lần. A = “ra số chẵn”, B = “ra số lớn hơn 4”, C = “ra số lẻ”.

a. Tính P(A), P(B), P(A ∩ B). A và B có độc lập không?

b. A và C có xung khắc không? Có độc lập không?

**Bài 3 — Bayes trong phát hiện sự cố hiếm.** Trong số các máy đang hoạt động, **5% có lỗi cần sửa**. Một phép kiểm tra phát hiện **80% máy có lỗi** và cảnh báo nhầm **20% máy không lỗi**. Tính P(máy có lỗi | được cảnh báo). Giải thích vì sao kết quả không phải 80%.

**Bài 4 — Prior thay đổi.** Với một đặc trưng nhị phân X, giả sử:

- P(spam) = 0,20.
- P(X = 1 | spam) = 0,80.
- P(X = 1 | không spam) = 0,20.

Nếu biết X = 1, tính P(spam | X = 1). Nếu P(spam) đổi thành 0,50 trong khi hai likelihood giữ nguyên, posterior mới bằng bao nhiêu?

---

## 12. Đáp án tự đối chiếu

**Bài 1.** Trong 400 yêu cầu, có **80 lỗi** và **320 không lỗi**. Bị đánh dấu là **60 + 40 = 100**, không bị đánh dấu là **300**. Lỗi nhưng không bị đánh dấu: **80 − 60 = 20**.

- **P(D | L) = 60/80 = 75%**.
- **P(L | D) = 60/100 = 60%**.
- **P(L | Dᶜ) = 20/300 ≈ 6,67%**.
- P(L) = 80/400 = 20%, khác P(L | D) = 60%; do đó **L và D không độc lập**.

**Bài 2.** A = {2, 4, 6}, B = {5, 6}, C = {1, 3, 5}.

- P(A) = 3/6 = 1/2; P(B) = 2/6 = 1/3; P(A ∩ B) = 1/6.
- Vì **P(A)P(B) = (1/2)(1/3) = 1/6**, **A và B độc lập**.
- A ∩ C = ∅ nên **A và C xung khắc**; chúng **không độc lập** vì P(A)P(C) = 1/4 khác 0.

**Bài 3.** Đặt H = “máy có lỗi”, E = “được cảnh báo”. Theo Bayes:

**P(H | E) = (0,80 × 0,05) / [(0,80 × 0,05) + (0,20 × 0,95)]**

**= 0,04/0,23 ≈ 17,39%**.

Tỷ lệ **80%** là P(E | H) — tỷ lệ phát hiện khi máy thực sự lỗi — chứ không phải P(H | E). Với lỗi chỉ chiếm 5%, nhiều cảnh báo đến từ nhóm máy không lỗi rất lớn.

**Bài 4.** Với prior spam = 0,20:

**P(spam | X = 1) = (0,80 × 0,20) / [(0,80 × 0,20) + (0,20 × 0,80)] = 0,16/0,32 = 50%**.

Với prior spam = 0,50:

**P(spam | X = 1) = (0,80 × 0,50) / [(0,80 × 0,50) + (0,20 × 0,50)] = 0,40/0,50 = 80%**.

Tỷ lệ spam nền thay đổi từ 20% lên 50% nên cùng bằng chứng X = 1 dẫn đến posterior thay đổi từ 50% lên 80%.

## 13. Ghi nhớ

- **Xác suất có điều kiện**: P(A | B) = P(A ∩ B)/P(B); phải xác định đúng **nhóm đã biết B**.
- **Độc lập**: P(A ∩ B) = P(A)P(B); khác với **xung khắc**, và có thể khác **độc lập có điều kiện**.
- **Xác suất toàn phần**: tính độ phổ biến của bằng chứng bằng cách cộng theo các trường hợp loại trừ nhau, bao phủ toàn bộ.
- **Bayes**: posterior ∝ likelihood × prior; tỷ lệ nền có thể quyết định độ đáng tin của cảnh báo.
- **Ứng dụng AI/ML**: dùng Bayes để suy luận từ bằng chứng, nhưng phải kiểm tra giả định, dữ liệu, rò rỉ thông tin, chất lượng dự báo trên dữ liệu mới và khả năng hiệu chuẩn xác suất.

Trước khi đưa một con số “có xác suất bao nhiêu” vào sản phẩm, hãy luôn hỏi: **Xác suất của điều gì, với điều kiện đã biết gì, được ước lượng từ nhóm dữ liệu nào và có còn đúng trong môi trường triển khai hay không?**
