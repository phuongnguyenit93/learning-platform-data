# Thực hiện kiểm định và mô hình thống kê bằng các hàm trong R

> **Nguyên tắc:** Chọn phép kiểm định hoặc mô hình theo **câu hỏi kinh doanh, loại biến, đơn vị quan sát và thiết kế thu thập dữ liệu**, không theo hàm R mình nhớ trước. Một kết quả tốt phải nói rõ **hiệu ứng ước lượng, độ bất định, điều kiện áp dụng và quyết định có thể thay đổi**, thay vì chỉ báo một giá trị `p`.

Trong chương **Phân tích bằng R** của module **DATA_ANALYTICS**, ta chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. R giúp khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đề xuất khuyến nghị có căn cứ. Bài học này hướng dẫn sử dụng các hàm thống kê cốt lõi trong R để trả lời câu hỏi kinh doanh và kiểm tra giả định trước khi diễn giải.

**Sau bài học, người học có thể:**

1. Chuyển câu hỏi kinh doanh thành giả thuyết, biến kết quả, đơn vị quan sát và chỉ số hiệu ứng.
2. Chọn giữa `t.test()`, `prop.test()`, `fisher.test()`, `chisq.test()`, `wilcox.test()`, `aov()` và `cor.test()` tùy thiết kế.
3. Xây mô hình tuyến tính với `lm()` và mô hình logistic với `glm(family = binomial())`; diễn giải hệ số đúng thang đo.
4. Đọc `summary()`, `confint()`, `predict()`, phần dư và các kiểm tra chẩn đoán.
5. Phân biệt **ý nghĩa thống kê**, **ý nghĩa thực tiễn** và **quan hệ nhân quả**.
6. Viết phân tích tái lập với dữ liệu giả định, tự đối chiếu các con số và trình bày khuyến nghị có giới hạn.

## 1. Bắt đầu từ quyết định kinh doanh, không bắt đầu từ phép thử

Ví dụ một ứng dụng cho thuê vừa thử phiên bản quy trình đặt chỗ mới. Nhóm sản phẩm hỏi:

> “Phiên bản mới có làm tăng tỷ lệ người dùng hoàn tất đặt chỗ không, và mức tăng có đủ lớn để triển khai?”

Trước khi mở R, cần khóa:

| Thành phần | Quy tắc minh họa |
|---|---|
| **Đơn vị được phân nhóm** | Người dùng đủ điều kiện; mỗi người chỉ thuộc một nhóm trong thử nghiệm. |
| **Nhóm so sánh** | `control` (giao diện hiện tại) và `treatment` (giao diện mới). |
| **Biến kết quả** | `converted` bằng 1 nếu có đặt chỗ hợp lệ trong cửa sổ đo; 0 nếu không. |
| **Chỉ số** | Tỷ lệ chuyển đổi = số người chuyển đổi / tổng người đủ điều kiện trong nhóm. |
| **Hiệu ứng cần ước lượng** | `p_treatment - p_control`, đơn vị **điểm phần trăm**; có thể báo thêm tỷ số `p_treatment / p_control`. |
| **Giả thuyết không** | `H0: p_treatment = p_control`. |
| **Giả thuyết đối** | `H1: p_treatment ≠ p_control`, nếu chọn kiểm định hai phía từ trước. |
| **Ngưỡng quyết định** | Phải được phê duyệt dựa trên lợi ích, chi phí, rủi ro và guardrail; **không tự suy từ `p < 0,05`**. |

Nếu thử nghiệm được gán ngẫu nhiên đúng cách, đo kết quả cho toàn bộ người được phân nhóm theo thiết kế, không có nhiễu do đổi nhóm hay mất dữ liệu khác biệt, kết quả có thể hỗ trợ suy luận nhân quả về **tác động của việc được gán phiên bản mới**. Nếu chỉ so người tự chọn dùng giao diện mới và cũ, ngay cả giá trị `p` nhỏ cũng **không** tự chứng minh nhân quả.

### Các câu hỏi cần kiểm tra trước khi chạy hàm thống kê

- **Biến kết quả là gì?** Nhị phân chuyển đổi, số tiền liên tục, số lần đặt chỗ hay thời gian chờ?
- **Nhóm độc lập hay ghép cặp?** Hai tập người khác nhau, hay đo cùng chủ nhà trước và sau thay đổi?
- **Ai là đơn vị độc lập?** Người dùng, đơn, phiên truy cập, chủ nhà hay thành phố? Một người có nhiều phiên không tạo ra các quan sát độc lập chỉ bằng việc tăng số dòng.
- **Phạm vi đo?** Cửa sổ 7 ngày hay 30 ngày; kỳ nào đã đủ dữ liệu?
- **Chọn chỉ số trước hay sau khi nhìn kết quả?** Tìm thử rất nhiều chỉ số rồi chỉ báo chỉ số `p` nhỏ làm tăng rủi ro kết luận sai.
- **Thiếu dữ liệu/ngoại lệ?** Người chưa theo dõi đủ 7 ngày, các giao dịch thử nghiệm, trạng thái chưa chốt hoặc đơn bị đếm trùng phải được xử lý nhất quán.

## 2. Bản đồ chọn hàm kiểm định trong base R

Nhiều công cụ dưới đây thuộc gói `stats`, đi kèm cài đặt R tiêu chuẩn, nên ví dụ không bắt buộc cài thêm thư viện bên ngoài.

| Câu hỏi | Loại dữ liệu / thiết kế | Hàm R thường dùng | Lưu ý |
|---|---|---|---|
| Trung bình hai nhóm độc lập có khác? | Kết quả số liên tục, hai nhóm độc lập | `t.test(y ~ group, data = df)` | Mặc định là **Welch t-test**, không giả định phương sai hai nhóm bằng nhau. |
| Cùng đối tượng trước và sau có thay đổi trung bình? | Hai đo lường ghép cặp | `t.test(after, before, paired = TRUE)` | Kiểm tra phân phối **hiệu số trong từng cặp** và các cặp độc lập. |
| Tỷ lệ chuyển đổi hai nhóm có khác? | Số thành công / tổng số mỗi nhóm | `prop.test(x, n, correct = FALSE)` | Xấp xỉ mẫu lớn; cần đếm đúng đơn vị thử nghiệm. |
| Bảng phân loại 2×2 với số đếm nhỏ? | Biến phân loại, bảng chéo | `fisher.test(tab)` | Kiểm định chính xác theo bảng, thường hữu ích khi tần suất kỳ vọng thấp. |
| Hai biến phân loại có liên hệ? | Bảng chéo có đủ số đếm kỳ vọng | `chisq.test(tab)` | Kiểm định liên hệ, không tự suy quan hệ nhân quả. |
| Hai nhóm độc lập có phân phối/giá trị thứ hạng khác? | Kết quả số/thứ bậc, không muốn phụ thuộc giả định t-test | `wilcox.test(y ~ group, data = df)` | Không mặc định diễn giải là kiểm định **trung vị** khi hai phân phối có hình dạng khác nhau. |
| Nhiều nhóm có trung bình giống nhau? | Kết quả liên tục, từ ba nhóm trở lên | `aov(y ~ group, data = df)` | Kiểm tra giả định ANOVA và so sánh hậu kiểm phù hợp. |
| Hai biến số có tương quan? | Cặp giá trị số | `cor.test(x, y, method = "pearson")` hoặc `"spearman"` | Tương quan không chứng minh tác động. |
| Ước lượng kết quả liên tục theo biến giải thích | Mô hình hồi quy tuyến tính | `lm(y ~ x1 + x2, data = df)` | Kiểm tra phần dư, cấu trúc dữ liệu, dự báo ngoài mẫu. |
| Ước lượng xác suất chuyển đổi | Kết quả nhị phân 0/1 | `glm(y ~ x1 + x2, family = binomial(), data = df)` | Hệ số ở **thang log-odds**, không phải thay đổi xác suất trực tiếp. |

Không có hàm “tốt nhất” chung cho mọi bài toán. Nếu dữ liệu theo ngày có tự tương quan, người dùng lặp lại, kết quả là số đếm có độ phân tán lớn, hoặc thử nghiệm phân nhóm theo cửa hàng/thành phố, các kiểm định mặc định giả định quan sát độc lập có thể **không phù hợp**. Lúc đó cần kế hoạch mô hình hóa bổ sung (theo cụm, chuỗi thời gian, mô hình hỗn hợp...), không chỉ thay một tên hàm.

## 3. Tình huống A/B tự chứa: hai tỷ lệ chuyển đổi

**Đây là dữ liệu giả định để học**, được dựng có chủ đích cho phép tính. Không phải kết quả thử nghiệm thực tế hoặc bằng chứng rằng một giao diện đã gây ra thay đổi.

Giả sử có 240 người dùng, chia hai nhóm bằng nhau. Sau cửa sổ đo đã chốt:

| Nhóm | Số người | Chuyển đổi | Không chuyển đổi | Tỷ lệ |
|---|---:|---:|---:|---:|
| Control | 120 | 24 | 96 | **20,0%** |
| Treatment | 120 | 36 | 84 | **30,0%** |
| Tổng | 240 | 60 | 180 | **25,0%** |

Ba cách diễn giải chênh lệch:

- **Chênh lệch tuyệt đối:** `30% − 20% = +10 điểm phần trăm`.
- **Mức tăng tương đối:** `(30% − 20%) / 20% = +50%`.
- **Tỷ số chuyển đổi:** `30% / 20% = 1,5`.

**Không** được gọi +10 điểm phần trăm là “tăng 10%”. Chênh lệch tương đối là 50%; cách trình bày khác đơn vị dẫn đến quyết định kinh doanh khác.

### 3.1. Tạo dữ liệu hoàn chỉnh trong R

```r
# 240 người dùng, một dòng / người. Dữ liệu được dựng để minh họa.
trial <- data.frame(
  user_id = sprintf("U%03d", seq_len(240)),
  group = factor(
    rep(c("control", "treatment"), each = 120),
    levels = c("control", "treatment")
  ),
  converted = c(
    rep(1L, 24), rep(0L, 96),   # Control: 24 / 120
    rep(1L, 36), rep(0L, 84)    # Treatment: 36 / 120
  ),
  device = factor(
    rep(c("desktop", "mobile"), length.out = 240),
    levels = c("desktop", "mobile")
  )
)

stopifnot(
  nrow(trial) == 240L,
  !anyDuplicated(trial$user_id),
  all(trial$converted %in% c(0L, 1L)),
  identical(levels(trial$group), c("control", "treatment"))
)

tab <- table(trial$group, trial$converted)
print(tab)
#                 0  1
# control        96 24
# treatment      84 36

rates <- prop.table(tab, margin = 1)[, "1"]
print(rates)
#   control treatment
#       0.2       0.3

effect_pp <- 100 * unname(rates["treatment"] - rates["control"])
relative_lift <- unname(rates["treatment"] / rates["control"] - 1)
stopifnot(
  isTRUE(all.equal(effect_pp, 10)),
  isTRUE(all.equal(relative_lift, 0.5))
)
```

`user_id` là đơn vị quan sát của ví dụ. Trong hệ thống có nhiều sự kiện mỗi người, trước tiên phải gộp đúng grain “một người đã được gán thử nghiệm” và xác định `converted` trong cửa sổ; không dùng `nrow(events)` như số người.

### 3.2. Kiểm định hai tỷ lệ bằng prop.test()

```r
x <- c(control = 24L, treatment = 36L)    # Số người chuyển đổi
n <- c(control = 120L, treatment = 120L)  # Tổng người mỗi nhóm

test_prop <- prop.test(x = x, n = n, correct = FALSE)
print(test_prop)
print(test_prop$p.value)
print(test_prop$estimate)
print(test_prop$conf.int)
```

- `H0`: hai xác suất chuyển đổi bằng nhau; `H1`: khác nhau (mặc định kiểm định hai phía).
- Với số đếm này, xấp xỉ khi **không hiệu chỉnh liên tục** cho `p ≈ 0,074`, lớn hơn 0,05. Vì vậy dữ liệu **chưa cung cấp đủ bằng chứng để bác bỏ H0 ở ngưỡng 5%**, dù chênh lệch quan sát là +10 điểm phần trăm.
- **Không** kết luận hai phiên bản “bằng nhau”, “treatment vô tác dụng” hoặc “treatment chắc chắn tốt hơn”. Kết quả có thể chưa đủ chính xác do cỡ mẫu.
- Khi có hai nhóm, `prop.test()` báo khoảng tin cậy cho hiệu **nhóm thứ nhất trừ nhóm thứ hai** theo thứ tự `x`/`n`. Vì truyền `control` trước, hiệu được biểu diễn theo hướng `p_control − p_treatment`, tức khoảng quanh **−10 điểm phần trăm**. Khi báo “treatment trừ control”, phải đảo dấu **và đảo đầu mút** nếu chuyển khoảng.

Kiểm định được lựa chọn và ngưỡng ý nghĩa cần xác định từ thiết kế trước khi xem dữ liệu. `correct = FALSE` được đặt rõ để thống nhất phép xấp xỉ của ví dụ; trong báo cáo thật cần kiểm tra điều kiện áp dụng, cỡ mẫu, thiết kế gán nhóm và quy tắc kiểm định đã định trước.

### 3.3. Với bảng nhỏ: fisher.test()

```r
# Hàng: nhóm; cột: chuyển đổi và không chuyển đổi.
tab_2x2 <- matrix(
  c(24, 96, 36, 84),
  nrow = 2, byrow = TRUE,
  dimnames = list(
    group = c("control", "treatment"),
    outcome = c("converted", "not_converted")
  )
)
fisher_result <- fisher.test(tab_2x2)
print(fisher_result)
```

`fisher.test()` thường được cân nhắc khi số quan sát/ô kỳ vọng nhỏ và bảng 2×2 cần kiểm định chính xác theo điều kiện cố định các tổng biên. Nó có thể đưa ra `p` khác `prop.test()` do phương pháp khác nhau. **Không** chọn phương pháp sau khi nhìn kết quả chỉ vì phương pháp đó cho `p < 0,05`.

Khi đọc `odds ratio` của `fisher.test()` hoặc mô hình logistic, cần kiểm tra **thứ tự hàng/cột và nhóm tham chiếu**. Một tỷ số có thể được báo theo hướng control/treatment thay vì treatment/control; không suy ra “tăng 50% xác suất” từ odds ratio.

### 3.4. Báo cáo cho người ra quyết định

> “Trong dữ liệu mẫu, nhóm giao diện mới có tỷ lệ chuyển đổi **30%** trên 120 người, so với **20%** trên 120 người ở nhóm đối chứng; chênh lệch quan sát là **+10 điểm phần trăm** (tương đối +50%). Kiểm định hai phía bằng `prop.test(correct = FALSE)` cho `p` xấp xỉ **0,074**; ở mức ý nghĩa 5%, chưa đủ bằng chứng kết luận tỷ lệ khác nhau. Cần xem **khoảng tin cậy, tác động kinh tế, guardrail, cỡ mẫu và điều kiện ngẫu nhiên hóa** trước khi quyết định triển khai.”

Đó là báo cáo trung thực hơn cách nói “`p > 0,05` nên giao diện mới không có tác dụng”.

## 4. So sánh trung bình hai nhóm bằng t.test()

Một câu hỏi khác là: “Thời gian hoàn thành một luồng thao tác **trung bình** có khác giữa hai nhóm độc lập không?” Đây là **biến số liên tục**, không phải tỷ lệ chuyển đổi.

Ví dụ thứ hai **độc lập với bộ dữ liệu A/B ở mục 3**, cũng là dữ liệu tự tạo. Mỗi hàng là một người tham gia và thời gian thao tác tính bằng phút:

| Nhóm | Các giá trị (phút) | Trung bình |
|---|---|---:|
| Control | 12, 14, 13, 15, 11, 16, 14, 13 | **13,5** |
| Treatment | 10, 11, 12, 9, 13, 11, 10, 12 | **11,0** |

Trung bình treatment thấp hơn control **2,5 phút** trong mẫu này. Nhưng đó chỉ là chênh lệch quan sát; cần kiểm định và ước lượng độ bất định.

```r
flow <- data.frame(
  group = factor(
    rep(c("control", "treatment"), each = 8),
    levels = c("control", "treatment")
  ),
  minutes = c(
    12, 14, 13, 15, 11, 16, 14, 13,
    10, 11, 12, 9, 13, 11, 10, 12
  )
)

aggregate(minutes ~ group, data = flow, FUN = mean)
# control = 13.5; treatment = 11.0

welch <- t.test(minutes ~ group, data = flow)
print(welch)
print(welch$conf.int)

mean(flow$minutes[flow$group == "treatment"]) -
  mean(flow$minutes[flow$group == "control"])  # -2.5 phút
```

Mặc định `t.test()` dùng **Welch t-test** với phương sai hai nhóm không cần bằng nhau (`var.equal = FALSE`). Đây là lựa chọn khởi đầu thường hợp lý cho hai nhóm độc lập.

**Đọc chiều của khoảng tin cậy:** Khi dùng cú pháp `minutes ~ group`, thứ tự levels ở đây là control rồi treatment. R thường thể hiện ước lượng và khoảng tin cậy theo **mean(control) − mean(treatment) = +2,5 phút**, trong khi nhóm sản phẩm có thể báo **mean(treatment) − mean(control) = −2,5 phút**. Hãy ghi rõ chiều so sánh; nếu cần đổi chiều khoảng, đổi dấu và đảo hai đầu mút.

**Giả định đáng xem xét:** quan sát độc lập, cách lấy mẫu phù hợp, không có ngoại lệ cực đoan chưa được giải thích, và với mẫu nhỏ phân phối kết quả không quá xa giả định cho suy luận t-test. Welch không đòi hỏi hai phương sai bằng nhau nhưng không giải quyết việc một người có nhiều dòng hoặc phân phối bị chọn lọc sai.

### 4.1. Khi nào dùng Wilcoxon rank-sum?

Nếu thời gian bị lệch mạnh hoặc nhiều giá trị ngoại lệ, có thể kiểm tra một câu hỏi dựa trên **thứ hạng/phân phối** thay vì giả thiết so sánh trung bình theo t-test:

```r
rank_test <- wilcox.test(
  minutes ~ group,
  data = flow,
  exact = FALSE,
  conf.int = FALSE
)
print(rank_test)
```

`wilcox.test()` (hai nhóm độc lập) là phép **Wilcoxon rank-sum/Mann–Whitney** trong tình huống này. Nó không phải tự động là kiểm định “hai trung vị bằng nhau” nếu hình dạng và độ phân tán của hai phân phối khác nhau. Việc chuyển từ t-test sang Wilcoxon cần phục vụ **câu hỏi/giả định được nêu rõ**, không chỉ vì một phép có `p` nhỏ hơn.

### 4.2. Ghép cặp: cùng đối tượng trước và sau

Nếu đo **cùng tám chủ nhà** trước và sau khi cải tiến quy trình, hai số đo trong mỗi dòng có quan hệ với nhau:

```r
before <- c(0.50, 0.62, 0.58, 0.70, 0.55, 0.63, 0.60, 0.66)
after  <- c(0.55, 0.66, 0.57, 0.74, 0.60, 0.68, 0.62, 0.69)

paired_result <- t.test(after, before, paired = TRUE)
print(paired_result)

change <- after - before
mean(change)  # Chênh lệch trung bình sau - trước
```

`paired = TRUE` kiểm định **trung bình hiệu số trong từng cặp** bằng 0. Dùng hai nhóm độc lập cho số đo lặp của cùng người là sai cấu trúc dữ liệu. Ngược lại, không ghép cặp khi các quan sát không thể nối cùng một đối tượng đáng tin.

**Lưu ý nhân quả:** Trước–sau không có nhóm đối chứng có thể bị ảnh hưởng bởi mùa vụ, chiến dịch marketing hoặc thay đổi chính sách; `p` nhỏ chỉ cho thấy thay đổi đo được, **không chứng minh thay đổi đó do can thiệp**.

## 5. Hai biến phân loại và nhiều nhóm

### 5.1. chisq.test(): quan hệ giữa hai biến phân loại

Giả sử nhóm tiếp thị muốn xem mối liên hệ giữa kênh tiếp cận và việc có đặt chỗ. Đây là **một bộ dữ liệu giả định riêng**, không cộng vào dữ liệu A/B trước đó.

```r
channels <- matrix(
  c(
    40, 10,   # Organic: 40 không, 10 có
    25, 25,   # Paid:    25 không, 25 có
    35, 15    # Referral:35 không, 15 có
  ),
  nrow = 3, byrow = TRUE,
  dimnames = list(
    channel = c("organic", "paid", "referral"),
    converted = c("no", "yes")
  )
)
print(channels)

chi <- chisq.test(channels)
print(chi)
print(chi$expected)
```

`H0`: kênh và trạng thái chuyển đổi **độc lập** trong tổng thể theo điều kiện thiết kế lấy mẫu. Nếu điều kiện cho kiểm định xấp xỉ không đạt do ô kỳ vọng quá nhỏ, cần cân nhắc cách gộp nhóm **có lý do nghiệp vụ** hoặc kiểm định chính xác/thay thế thích hợp. Không gộp nhóm chỉ để “làm đẹp” giá trị `p`.

Dù phát hiện liên hệ, vẫn có thể tồn tại sự khác biệt về nhóm khách, thời điểm hoặc sản phẩm giữa các kênh. `chisq.test()` không phân biệt được những nguyên nhân đó.

### 5.2. aov(): so sánh trung bình từ ba nhóm trở lên

Ví dụ có ba kiểu hỗ trợ khách hàng và biến kết quả là số phút xử lý trung bình mỗi yêu cầu:

```r
support <- data.frame(
  method = factor(rep(c("self_help", "chat", "phone"), each = 6)),
  handle_minutes = c(
    5, 6, 4, 7, 5, 6,
    7, 8, 6, 9, 7, 8,
    10, 11, 9, 12, 10, 11
  )
)

fit_aov <- aov(handle_minutes ~ method, data = support)
summary(fit_aov)
TukeyHSD(fit_aov)
```

ANOVA đánh giá liệu **ít nhất một trung bình** giữa ba nhóm khác nhau trong khuôn khổ giả định. Nó không tự nói **cặp nào** khác; `TukeyHSD()` cung cấp so sánh cặp với kiểm soát lỗi cho họ so sánh tương ứng trong điều kiện phương pháp phù hợp.

Cần kiểm tra quan sát độc lập, phần dư, phương sai giữa các nhóm và thiết kế nghiên cứu. Với phương sai rất khác hoặc phân phối quá lệch, mô hình/kiểm định khác có thể phù hợp hơn; việc thay hàm không tự sửa sai lệch chọn mẫu.

### 5.3. cor.test(): tương quan không phải quan hệ nhân quả

`cor.test(x, y)` kiểm tra mối tương quan giữa hai biến số. `method = "pearson"` phù hợp khi quan tâm liên hệ tuyến tính và các giả định liên quan; `method = "spearman"` dựa vào thứ hạng, hữu ích khi quan hệ đơn điệu hoặc có ngoại lệ.

```r
traffic <- c(100, 130, 125, 150, 170, 160, 190, 205)
bookings <- c(9, 12, 10, 14, 15, 13, 18, 19)

cor.test(traffic, bookings, method = "pearson")
cor.test(traffic, bookings, method = "spearman", exact = FALSE)
```

Nếu traffic và booking tăng cùng nhau, có thể do lượng người dùng, chiến dịch, mùa vụ hoặc yếu tố thứ ba. Không được kết luận “tăng traffic **gây ra** tăng chuyển đổi” chỉ từ tương quan.

## 6. Mô hình tuyến tính với lm(): mô tả, ước lượng và dự báo

Một câu hỏi kinh doanh khác: “Số đặt chỗ được xác nhận mỗi ngày có quan hệ thế nào với số phiên truy cập đủ điều kiện và ngày cuối tuần?”

Ta tạo **30 ngày giả định riêng**, không lấy từ dữ liệu A/B hay số phút phía trên. Đây là dữ liệu mô phỏng minh họa cách gọi hàm; **không dùng các ước lượng của mô phỏng như bằng chứng kinh doanh thực tế**.

### 6.1. Dữ liệu và mô hình

```r
days <- seq.Date(
  as.Date("2026-12-01"),
  by = "day",
  length.out = 30
)
day_index <- seq_along(days)

daily_ops <- data.frame(
  date = days,
  eligible_visits = 1100 + 10 * day_index + 45 * (day_index %% 7),
  weekend = as.integer(format(days, "%u") %in% c("6", "7"))
)

daily_ops$confirmed_bookings <- round(
  15 + 0.035 * daily_ops$eligible_visits +
    6 * daily_ops$weekend +
    rep(c(-2, 0, 3, -1, 1), length.out = nrow(daily_ops))
)

stopifnot(
  nrow(daily_ops) == 30,
  all(daily_ops$eligible_visits > 0),
  all(daily_ops$confirmed_bookings >= 0),
  !anyDuplicated(daily_ops$date)
)

# Đích là biến liên tục xấp xỉ/số lượng ngày trong ví dụ.
fit_lm <- lm(
  confirmed_bookings ~ eligible_visits + weekend,
  data = daily_ops
)

print(summary(fit_lm))
print(coef(fit_lm))
print(confint(fit_lm))
```

Với mô hình này, dạng tổng quát là:

\[
\widehat{\text{confirmed bookings}}
= \beta_0
+ \beta_1 \times \text{eligible visits}
+ \beta_2 \times \text{weekend}.
\]

Cách diễn giải:

- `β1`: số đặt chỗ dự đoán thay đổi khi `eligible_visits` tăng thêm **1 phiên**, **giữ nguyên** biến `weekend` trong mô hình. Nhân hệ số với 100 nếu muốn diễn giải theo 100 phiên.
- `β2`: chênh lệch trung bình điều kiện giữa ngày cuối tuần (`weekend = 1`) và ngày thường (`weekend = 0`), tại cùng `eligible_visits`, trong phạm vi mô hình.
- `β0`: dự đoán khi visits = 0 và weekend = 0, có thể **ngoài phạm vi dữ liệu quan sát**. Không suy nó thành “đặt chỗ nền” có thật nếu điều kiện đó không có trong dữ liệu.

**Phân biệt suy luận với nhân quả:** `summary(lm)` trả ước lượng, sai số chuẩn, thống kê t và `p` theo giả định mô hình. Nhưng tăng traffic có thể đi cùng chiến dịch hoặc mùa vụ; hệ số không mặc nhiên là tác động nhân quả của việc mua thêm một phiên truy cập.

### 6.2. Dùng predict() và kiểm tra ngoài mẫu theo thời gian

Dự báo phải được đánh giá trên dữ liệu chưa dùng huấn luyện, và với chuỗi thời gian cần **giữ đúng thứ tự thời gian**:

```r
train <- daily_ops[1:23, ]
test  <- daily_ops[24:30, ]

model_train <- lm(
  confirmed_bookings ~ eligible_visits + weekend,
  data = train
)

test$predicted <- predict(model_train, newdata = test)
mae <- mean(abs(test$confirmed_bookings - test$predicted))

print(test[, c("date", "confirmed_bookings", "predicted")])
print(mae)
```

`MAE` là trung bình độ lệch tuyệt đối, có cùng đơn vị **đặt chỗ/ngày**. Chia ngẫu nhiên ngày vào train/test có thể tạo cái nhìn quá lạc quan nếu các ngày liền kề có cùng xu hướng hoặc mô hình đã học thông tin từ tương lai.

Chú ý `eligible_visits` có sẵn ở ngày dự đoán hay không: nếu khi dự báo tương lai bạn **chưa biết** số phiên truy cập của ngày đó, mô hình đang dự báo có điều kiện trên biến đầu vào giả định, không phải dự báo hoàn toàn từ dữ liệu hiện có. Khi đó cần xây kịch bản visits hoặc dự báo visits riêng.

### 6.3. Kiểm tra phần dư và giả định

```r
res <- residuals(fit_lm)
fitted_values <- fitted(fit_lm)

stopifnot(length(res) == nrow(daily_ops))
print(summary(res))

# Có thể vẽ khi học trong môi trường R có thiết bị đồ họa:
# par(mfrow = c(2, 2))
# plot(fit_lm)
# par(mfrow = c(1, 1))
```

Cần xem xét: quan hệ có tuyến tính trong phạm vi dữ liệu không, độ phân tán phần dư có đổi theo dự đoán không, điểm ngoại lệ/ảnh hưởng cao, phân phối phần dư nếu cần suy luận, và đặc biệt **tự tương quan theo ngày**. Một mô hình có `R²` cao nhưng sai những ngày quan trọng hoặc rò rỉ dữ liệu vẫn có thể vô dụng để quyết định.

Vì `confirmed_bookings` là **số đếm**, `lm()` chỉ là điểm khởi đầu minh họa. Khi mục tiêu cần mô hình hóa số đếm hoặc tỷ lệ theo exposure, có thể cân nhắc mô hình đếm như Poisson hoặc negative binomial với giả định phù hợp.

## 7. glm(): mô hình logistic cho kết quả nhị phân

Quay lại bộ dữ liệu 240 người dùng ở mục 3. Nếu muốn mô tả xác suất chuyển đổi theo nhóm thử nghiệm và thiết bị, dùng **hồi quy logistic**:

```r
fit_logit <- glm(
  converted ~ group + device,
  data = trial,
  family = binomial(link = "logit")
)

print(summary(fit_logit))
print(coef(fit_logit))

# Hệ số logistic ở thang log-odds; exponentiate thành odds ratio.
odds_ratios <- exp(coef(fit_logit))
print(odds_ratios)

# Khoảng tin cậy kiểu Wald để minh họa, không phải mọi tình huống đều tối ưu.
or_ci_wald <- exp(confint.default(fit_logit))
print(or_ci_wald)
```

### 7.1. Hiểu đúng hệ số logistic

Mô hình có dạng:

\[
\log\left(\frac{p}{1-p}\right)
= \beta_0 + \beta_1\,I(\text{treatment})
+ \beta_2\,I(\text{mobile}).
\]

- `β1` là thay đổi ở **log-odds** khi treatment so với control, giữ nguyên device.
- `exp(β1)` là **odds ratio**, không phải tỷ số xác suất.
- Với bộ dữ liệu tạo mẫu cân đối theo device, tỷ lệ 20% và 30% tương ứng odds = `0,2/0,8 = 0,25` và `0,3/0,7 ≈ 0,4286`. Odds ratio của treatment so với control khoảng **1,714**, khác tỷ số tỷ lệ **1,5**.
- Không được nói “odds ratio 1,714 nghĩa là xác suất tăng 71,4%”. Odds và xác suất không đồng nhất.

**Chú ý:** Dữ liệu mẫu được dựng có chủ đích nên cấu trúc cân đối theo device. Dùng bộ dữ liệu này để học cú pháp và diễn giải, **không dùng giá trị `p` hoặc hệ số như bằng chứng sản phẩm**.

### 7.2. Từ hệ số về xác suất với predict(type = "response")

```r
new_users <- data.frame(
  group = factor(
    c("control", "treatment"),
    levels = levels(trial$group)
  ),
  device = factor(
    c("mobile", "mobile"),
    levels = levels(trial$device)
  )
)

probabilities <- predict(
  fit_logit,
  newdata = new_users,
  type = "response"
)
print(probabilities)  # Xác suất dự đoán nằm trong [0, 1].
```

`type = "response"` trả xác suất chuyển đổi trên thang tự nhiên; `type = "link"` trả giá trị log-odds. Khi dự đoán cho dữ liệu mới, phải giữ **cùng levels và cách mã hóa factor**. Trường chưa từng xuất hiện lúc huấn luyện có thể khiến dự đoán thất bại hoặc không còn ý nghĩa.

Nếu có **separation** (một biến dự đoán hoàn hảo kết quả) hoặc quá ít ca chuyển đổi, ước lượng logistic thông thường có thể không ổn định, sai số chuẩn rất lớn và cảnh báo hội tụ. Khi đó cần xem lại dữ liệu/thiết kế hoặc phương pháp chuyên biệt; không bỏ qua warning.

### 7.3. So sánh với prop.test()

`prop.test()` trả lời câu hỏi **hai tỷ lệ gộp có khác không**. `glm()` có thể mô tả xác suất chuyển đổi có điều kiện theo **nhiều biến** và tạo dự đoán. Hai cách phù hợp với hai mục tiêu khác nhau; không mặc định mô hình nhiều biến “đúng hơn” nếu biến được thêm là **biến hậu can thiệp** gây sai lệch. Trong thử nghiệm ngẫu nhiên, mô hình điều chỉnh chỉ nên dùng các biến tiền can thiệp theo thiết kế và quy tắc phân tích đã xác định.

## 8. Mô hình số đếm: Poisson và offset khi cần

Một ngày có số đặt chỗ 50 khi có 1.000 phiên truy cập không giống ngày có 50 đặt chỗ khi có 3.000 phiên. Nếu kết quả là **số đếm**, có thể xét mô hình Poisson với `offset(log(exposure))` để mô hình hóa **tỷ suất theo số phiên đủ điều kiện**, khi giả định hợp lý.

```r
fit_poisson <- glm(
  confirmed_bookings ~ weekend + offset(log(eligible_visits)),
  data = daily_ops,
  family = poisson(link = "log")
)

print(summary(fit_poisson))
print(exp(coef(fit_poisson)))  # Rate ratio theo thang tự nhiên

# Kiểm tra sơ bộ mức độ phân tán so với mô hình Poisson.
dispersion <- sum(residuals(fit_poisson, type = "pearson")^2) /
  df.residual(fit_poisson)
print(dispersion)
```

Hệ số `weekend` sau khi `exp()` có thể được đọc như **tỷ số tỷ suất** cuối tuần/ngày thường theo mô hình, không phải số đặt chỗ tăng tuyệt đối. `eligible_visits` phải dương và thực sự là exposure phù hợp với định nghĩa tỷ suất.

Nếu phương sai số đếm lớn hơn đáng kể mức Poisson dự kiến (**overdispersion**), sai số chuẩn Poisson có thể không đáng tin. Cần kiểm tra và cân nhắc `quasipoisson`, mô hình negative binomial hoặc cách khác phù hợp. Dữ liệu theo ngày còn có thể tự tương quan; kiểm tra overdispersion **không thay thế** kiểm tra tính độc lập theo thời gian.

## 9. Dùng summary(), confint() và predict() đúng vai trò

| Hàm | Câu hỏi trả lời | Cần tránh |
|---|---|---|
| `summary(test_object)` hoặc `print(test_object)` | Kết quả kiểm định gồm thống kê, `p`, ước lượng và thường có thông tin độ bất định. | Chỉ lấy `p` mà bỏ qua đơn vị hiệu ứng và thiết kế. |
| `summary(lm_fit)` | Hệ số, sai số chuẩn, thống kê t, `R²` và các thước đo theo giả định. | Xem hệ số hồi quy là nhân quả mặc định. |
| `summary(glm_fit)` | Hệ số trên **thang link**, sai số chuẩn, thống kê z và các chỉ số mô hình. | Diễn giải log-odds như phần trăm xác suất. |
| `confint(model)` | Khoảng tin cậy cho tham số mô hình theo phương pháp hàm hỗ trợ. | Gọi khoảng tin cậy là “xác suất 95% tham số thực sự nằm trong khoảng” trong diễn giải tần suất. |
| `confint.default(model)` | Khoảng Wald xấp xỉ dựa trên sai số chuẩn. | Dùng máy móc trong mẫu nhỏ, likelihood bất thường hoặc separation. |
| `predict(model, newdata, type = ...)` | Dự đoán trên dữ liệu mới, ở thang thích hợp. | Dự đoán ngoài vùng dữ liệu rồi xem kết quả chắc chắn. |
| `residuals(model)`, `fitted(model)` | Dữ liệu để xem lỗi mô hình và mức phù hợp. | Tin rằng `p` nhỏ đồng nghĩa mô hình được chỉ định đúng. |

Khoảng tin cậy phản ánh độ bất định do lấy mẫu **dưới giả định của phương pháp**. Một khoảng rộng còn phù hợp cả tác động âm lẫn dương nghĩa là dữ liệu chưa đủ chính xác để chốt quyết định dựa riêng vào hiệu ứng đó. Một khoảng hẹp trên dữ liệu bị thiên lệch hoặc sai định nghĩa vẫn có thể dẫn tới khuyến nghị sai.

## 10. Những lỗi dễ mắc khi làm kiểm định và mô hình trong R

| Lỗi | Tại sao nguy hiểm | Cách xử lý |
|---|---|---|
| Dùng `t.test()` cho tỷ lệ nhị phân rồi mặc định suy luận như biến liên tục | Phương sai/độ bất định có cấu trúc riêng, đặc biệt mẫu nhỏ hoặc tỷ lệ gần 0/1. | Với tỷ lệ, cân nhắc `prop.test()`, `fisher.test()` hoặc `glm(binomial)`. |
| Gọi `t.test(before, after)` như hai mẫu độc lập trong khi cùng người | Bỏ quan hệ trong từng cặp, sai sai số chuẩn. | `paired = TRUE` nếu dữ liệu ghép cặp thật và câu hỏi là hiệu số cặp. |
| Đếm từng event như một người | Người có nhiều sự kiện bị nhân số quan sát, vi phạm độc lập. | Xác định grain, gộp theo đơn vị ngẫu nhiên hóa/đo lường. |
| Đảo thứ tự levels của factor nhưng giữ nguyên diễn giải dấu | Hiệu ứng, khoảng tin cậy và odds ratio có thể đảo chiều. | Khóa `levels = c("control", "treatment")`; báo rõ reference. |
| Bỏ qua NA bằng `na.omit()` mà không đo mức ảnh hưởng | Kết quả có thể chỉ còn tập quan sát được chọn lọc. | Báo số thiếu theo nhóm, lý do thiếu và phân tích nhạy cảm. |
| Chỉ báo `p < 0,05` | Không biết hiệu ứng lớn hay nhỏ, có lợi hay có hại, CI có rộng không. | Báo ước lượng, CI, kích thước mẫu, guardrail, ngưỡng kinh doanh. |
| Chạy hàng chục kiểm định rồi chỉ chọn kết quả đẹp | Tăng lỗi loại I do nhiều so sánh. | Xác định metric chính từ trước, kiểm soát nhiều kiểm định khi phù hợp. |
| Xem `p > 0,05` là bằng chứng hai nhóm bằng nhau | Có thể do thiếu lực kiểm định. | Xem CI và mục tiêu phân tích; nghiên cứu tương đương cần thiết kế riêng. |
| Đưa biến hậu can thiệp vào mô hình điều chỉnh A/B | Có thể tạo thiên lệch và đổi estimand. | Xác định rõ biến tiền can thiệp và kế hoạch điều chỉnh trước. |
| Huấn luyện và đánh giá trên cùng dữ liệu | Sai số dự báo có thể quá lạc quan. | Chia tập hợp lý; chuỗi thời gian dùng chia theo thời gian. |
| Coi tương quan/hệ số hồi quy là tác động nhân quả | Nhiễu, chọn mẫu, đảo chiều nhân quả vẫn có thể tồn tại. | Dùng thiết kế nhân quả và giả định được kiểm chứng. |
| Bỏ qua cảnh báo về hội tụ, phương sai hoặc residuals | `p` và dự đoán có thể không đáng tin. | Kiểm tra chẩn đoán và thử mô hình phù hợp hơn. |
| Không bảo toàn version dữ liệu và R package | Kết quả khó tái lập sau thay đổi dữ liệu hoặc phần mềm. | Lưu snapshot, mã, phiên bản R, phương pháp và seed nếu có ngẫu nhiên. |

### 10.1. Xử lý giá trị thiếu trước khi chạy test

`lm()` và `glm()` thường xử lý dòng có giá trị thiếu theo chính sách `na.action`, có thể dẫn tới số quan sát dùng thực tế nhỏ hơn dữ liệu đầu vào. Hãy kiểm tra:

```r
# Ví dụ kiểm soát số dòng dùng trong mô hình.
nrow(daily_ops)
nobs(fit_lm)
sum(complete.cases(daily_ops[
  , c("confirmed_bookings", "eligible_visits", "weekend")
]))
```

Nếu thiếu dữ liệu có liên quan đến nhóm thử nghiệm hoặc kết quả, xóa dòng có thể tạo sai lệch; không coi `na.omit` là một bước vô hại. Cần phân tích cơ chế thiếu dữ liệu và chính sách xử lý phù hợp.

### 10.2. Tính độc lập, cỡ mẫu và sức mạnh kiểm định

Ví dụ kiểm định tỷ lệ tại mục 3 có 120 người/nhóm và chênh lệch 10 điểm phần trăm nhưng `p` xấp xỉ 0,074. Điều này không mâu thuẫn: **hiệu ứng quan sát** có thể trông lớn nhưng **độ bất định** vẫn rộng. Cỡ mẫu cần được lập kế hoạch theo tỷ lệ nền, hiệu ứng tối thiểu quan trọng, mức ý nghĩa, lực kiểm định và thiết kế phân nhóm.

Nếu thử nghiệm phân nhóm theo thành phố nhưng phân tích 10.000 người như 10.000 quan sát độc lập, sai số chuẩn có thể bị đánh giá quá thấp. Đơn vị ngẫu nhiên hóa và cấu trúc cụm cần được phản ánh trong cách tính bất định.

## 11. Quy trình hoàn chỉnh từ câu hỏi đến kết luận

```mermaid
flowchart TD
    A["Câu hỏi kinh doanh và quyết định"] --> B["Chốt metric, grain, kỳ đo, hiệu ứng"]
    B --> C["Thiết kế: ngẫu nhiên/quan sát/ghép cặp, cỡ mẫu"]
    C --> D["Kiểm tra dữ liệu: trùng, NA, cân bằng, bất thường"]
    D --> E["Khám phá và mô tả theo nhóm"]
    E --> F["Chọn phép kiểm định hoặc mô hình theo biến/giả định"]
    F --> G["Chạy R, đọc hệ số, CI, p-value"]
    G --> H["Chẩn đoán, kiểm tra độ nhạy và ngoài mẫu"]
    H --> I["Hiệu ứng thực tế, guardrail, giới hạn"]
    I --> J["Khuyến nghị và kế hoạch đánh giá tiếp"]
```

Một bản báo cáo tối thiểu nên nêu:

1. **Câu hỏi/estimand:** muốn ước lượng chênh lệch tỷ lệ, chênh lệch trung bình, odds ratio, rate ratio hay giá trị dự báo?
2. **Dữ liệu và thiết kế:** nhóm nào, bao nhiêu quan sát, nguồn, kỳ đo, ngẫu nhiên hay quan sát, xử lý bản ghi trùng/NA thế nào?
3. **Phương pháp:** hàm R dùng, các tham số quan trọng, kiểm định một/hai phía, nhóm tham chiếu, cấu trúc phụ thuộc.
4. **Kết quả:** điểm ước lượng, đơn vị, khoảng tin cậy, `p` nếu có, kiểm tra điều kiện và chất lượng mô hình.
5. **Ý nghĩa kinh doanh:** so với ngưỡng chi phí/lợi ích/guardrail đã thống nhất thì có đáng triển khai không?
6. **Giới hạn và bước tiếp:** dữ liệu chưa đủ, sai lệch chọn mẫu, độ bất định, nhu cầu thí nghiệm lại, kiểm tra tăng trưởng hoặc giám sát sau triển khai.

## 12. Bài tập tự kiểm tra

Các bài sau độc lập theo từng bộ dữ liệu ví dụ trong bài, không gộp chúng thành một tập chung.

**Bài 1 — Chọn kiểm định.** Có hai nhóm người dùng độc lập: 24/120 người control chuyển đổi và 36/120 người treatment chuyển đổi. Hãy nêu H0/H1, chỉ số chênh lệch tuyệt đối, chênh lệch tương đối và tên một hàm R phù hợp.

**Bài 2 — Đọc `p`.** `prop.test(correct = FALSE)` của ví dụ cho `p ≈ 0,074`. Với ngưỡng 5%, bạn được và không được kết luận điều gì? Một kết luận chỉ nói “không có khác biệt” có vấn đề gì?

**Bài 3 — Chọn t-test.** Hai nhóm độc lập có thời gian xử lý trung bình 13,5 và 11,0 phút. Nên dùng `t.test(minutes ~ group)` hay `t.test(after, before, paired = TRUE)`? Nếu cùng tám người được đo trước/sau thì câu trả lời thay đổi thế nào?

**Bài 4 — Chiều hiệu ứng.** Nếu `t.test(minutes ~ group)` báo mean(control) − mean(treatment) = +2,5 phút, nhóm sản phẩm muốn nói “treatment giảm bao nhiêu phút” thì phải đổi chiều ra sao?

**Bài 5 — Odds và xác suất.** Tỷ lệ chuyển đổi là 20% ở control và 30% ở treatment. Tính tỷ số xác suất và odds ratio; giải thích vì sao hai giá trị không bằng nhau.

**Bài 6 — Kiểm định hay mô hình?** Muốn ước lượng xác suất chuyển đổi theo nhóm và thiết bị, chọn `glm()` với family nào? Muốn dự đoán xác suất thay vì log-odds cần đặt `type` nào trong `predict()`?

**Bài 7 — Sai lầm nhân quả.** Một hồi quy cho thấy mỗi 100 phiên truy cập tăng đi kèm nhiều đặt chỗ hơn. Vì sao điều này chưa chứng minh mua thêm 100 phiên sẽ tạo ra đúng số đơn tăng theo hệ số?

**Bài 8 — Dự báo theo ngày.** Có 30 ngày dữ liệu, mục tiêu là dự báo tương lai. Vì sao chia train/test theo thứ tự thời gian thường hợp lý hơn việc trộn ngẫu nhiên? Hãy nêu một hạn chế nếu predictor visits ngày tương lai chưa biết.

**Bài 9 — Nhiều phép thử.** Nhóm chạy 30 kiểm định rồi chọn duy nhất một metric có `p < 0,05`. Vấn đề thống kê là gì và nên tổ chức kế hoạch phân tích ra sao?

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** H0: `p_control = p_treatment`; H1: khác nhau (hai phía). Chênh lệch = **+10 điểm phần trăm** treatment − control, mức tăng tương đối **+50%**. Dùng `prop.test(x = c(24, 36), n = c(120, 120), correct = FALSE)`; cần ghi thứ tự nhóm khi đọc CI.
- **Bài 2:** Ở ngưỡng 5%, **chưa bác bỏ H0** với phép kiểm định đã chọn. Không được chứng minh hai tỷ lệ bằng nhau hay không có tác động. Cần xem hiệu ứng, khoảng tin cậy, cỡ mẫu và tiêu chuẩn quyết định trước thí nghiệm.
- **Bài 3:** Hai nhóm độc lập dùng `t.test(minutes ~ group)` (Welch mặc định). Nếu cùng người trước/sau và ghép cặp tin cậy thì dùng `t.test(after, before, paired = TRUE)`.
- **Bài 4:** Treatment − control = **−2,5 phút**. Nếu đổi hướng một khoảng tin cậy, phải đổi dấu và đảo hai đầu mút để giữ thứ tự từ thấp đến cao.
- **Bài 5:** Tỷ số xác suất = `0,3/0,2 = 1,5`. Odds control = `0,2/0,8 = 0,25`; odds treatment = `0,3/0,7 ≈ 0,4286`; odds ratio treatment/control ≈ **1,714**. Nó không có nghĩa xác suất tăng 71,4%.
- **Bài 6:** Dùng `glm(converted ~ group + device, family = binomial(link = "logit"))`; `predict(..., type = "response")` cho xác suất.
- **Bài 7:** Có thể có yếu tố gây nhiễu (chiến dịch, chất lượng traffic, mùa vụ), đảo chiều nhân quả và sai lệch chọn mẫu. Hồi quy quan sát ước lượng liên hệ có điều kiện, không tự nhận diện tác động nhân quả.
- **Bài 8:** Chia theo thời gian gần với nhiệm vụ dự đoán tương lai và giảm rủi ro rò rỉ từ ngày tương lai vào train. Nếu không biết visits tương lai, cần dự báo/đặt kịch bản cho visits, không thể coi đó là dữ liệu có sẵn chắc chắn.
- **Bài 9:** Có nguy cơ **nhiều kiểm định / chọn kết quả thuận lợi** (false positives). Nên xác định trước metric chính, cách xử lý nhiều so sánh, ngưỡng quyết định, rồi báo minh bạch toàn bộ kết quả quan trọng.

</details>

## Ghi nhớ

- Chọn `t.test`, `prop.test`, `fisher.test`, `chisq.test`, `aov`, `cor.test`, `lm` hay `glm` theo **câu hỏi, kiểu dữ liệu và thiết kế**, không theo kết quả `p` mong muốn.
- Luôn báo **hiệu ứng, đơn vị, khoảng tin cậy và giả định**, không chỉ `p`; `p > 0,05` không chứng minh hai nhóm tương đương.
- Phân biệt **nhóm độc lập với ghép cặp**, đơn vị người dùng với bản ghi sự kiện, và **odds ratio** với tỷ số xác suất.
- `lm` phục vụ mô hình hóa kết quả liên tục, `glm(binomial)` cho nhị phân; mô hình số đếm có giả định riêng và cần chẩn đoán.
- **Tương quan, hồi quy hoặc thay đổi trước–sau không tự chứng minh nhân quả**. Kết luận kinh doanh cần thiết kế đo lường, chất lượng dữ liệu và phân tích độ bất định phù hợp.

