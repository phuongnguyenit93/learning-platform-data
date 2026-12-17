# Tính đến sự phụ thuộc trong cụm khi ước lượng sai số và cỡ mẫu

> **Chương:** Thử nghiệm nâng cao  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** nhận diện phụ thuộc giữa các quan sát cùng cụm; phân biệt đơn vị ngẫu nhiên hóa với đơn vị đo kết quả; tính **intracluster correlation coefficient (ICC)**, **design effect**, sai số chuẩn và cỡ mẫu có hiệu chỉnh cụm; đọc kết quả từ phân tích theo cụm, hiểu sự khác biệt giữa phương pháp xấp xỉ và phân tích trực tiếp trên cụm; kiểm tra thiết kế, sai số, ý nghĩa kinh doanh và khả năng suy rộng trước khi công bố A/B test.

## 1. Có 4.000 khách hàng nhưng chỉ có 40 đơn vị ngẫu nhiên hóa

Giả sử một chuỗi bán lẻ muốn thử **quy trình tư vấn B** so với quy trình hiện hành **A**. Mỗi cửa hàng chỉ được áp dụng **một quy trình** trong kỳ thử nghiệm, vì nhân viên cùng cửa hàng không thể vận hành hai chính sách độc lập mà không tạo nhiễm chéo.

Nhóm phân ngẫu nhiên **40 cửa hàng** thành hai arm:

- **20 cửa hàng** áp dụng A;
- **20 cửa hàng** áp dụng B;
- Trong kỳ đo, mỗi cửa hàng có **100 khách đủ điều kiện** được theo dõi;
- Tổng cộng **4.000 khách**, nhưng **đơn vị được random là 40 cửa hàng**, không phải 4.000 khách.

Nếu người phân tích coi tất cả 4.000 khách là **4.000 lần thử độc lập**, họ có thể báo khoảng tin cậy quá hẹp và p-value quá nhỏ. Khách của cùng một cửa hàng có thể chia sẻ **nhân viên, vị trí, lịch khuyến mại, tệp khách và điều kiện vận hành**, khiến các kết quả chuyển đổi **tương quan trong cụm**.

**Câu hỏi kinh doanh:** quy trình B có tăng **tỷ lệ khách mua hàng** so với A trong tổng thể cửa hàng mục tiêu hay không, và mức tăng có đủ đáng triển khai? Để trả lời, phải dùng cách ước lượng **độ bất định phù hợp với phân bổ theo cửa hàng**, đồng thời lên kế hoạch đủ **số cửa hàng**, không chỉ đủ tổng số khách.

**Ý chính:** khi randomization ở cấp cửa hàng, việc có thêm hàng nghìn khách trong **cùng vài cửa hàng** không tạo ra lượng thông tin tương đương hàng nghìn khách được phân bổ độc lập. **Số cụm độc lập** rất quan trọng.

## 2. Xác định cụm và đơn vị nghiên cứu trước khi tính

### 2.1. Ba loại đơn vị thường bị nhầm

| Loại đơn vị | Ví dụ trong bài | Vì sao quan trọng? |
|:--|:--|:--|
| **Đơn vị ngẫu nhiên hóa** (*randomization unit*) | Cửa hàng | Quy trình A/B được phân ở cấp này; bảo đảm ngẫu nhiên hóa không tự mở rộng sang khách trong cửa hàng. |
| **Đơn vị quan sát** (*observation unit*) | Khách hàng | Biến `converted=1/0` được đo trên từng khách. |
| **Đơn vị/cấp suy luận độc lập** | Cửa hàng trong thiết kế này | Khi ước lượng phương sai phải xét sự phụ thuộc của các khách thuộc cùng cửa hàng. |

**Cụm** có thể là cửa hàng, lớp học, bệnh viện, hộ gia đình, phường/xã, địa bàn quảng cáo, đội bán hàng hoặc một nhóm người có quan hệ tương tác. Cụm không phải chỉ là một nhãn để nhóm bảng: nó phản ánh **cơ chế can thiệp, phụ thuộc và lấy mẫu thực tế**.

Nếu mỗi khách được random riêng nhưng có nhiều phiên giao dịch, một vấn đề khác xảy ra: **nhiều bản ghi của cùng một khách không độc lập**. Khi đó có thể cần gom về một người hoặc tính SE theo người, dù đơn vị randomization cũng chính là người. Không được lấy bất kỳ cột `store_id` nào làm cụm theo thói quen mà không kiểm tra **nguồn phụ thuộc**.

### 2.2. Estimand của thử nghiệm theo cụm

Gọi `T_j=1` khi cửa hàng `j` được gán B, `T_j=0` khi gán A. Với khách `i` trong cửa hàng `j`, `Y_{ij}=1` nếu khách mua trong cửa sổ theo dõi đã định; ngược lại bằng 0.

Hai mục tiêu thường gặp:

1. **Trung bình theo khách hàng** (*individual-average effect*): thay đổi xác suất mua của **một khách lấy ngẫu nhiên** từ tổng thể khách mục tiêu khi cửa hàng của khách nhận B thay A.
2. **Trung bình theo cửa hàng** (*cluster-average effect*): thay đổi **tỷ lệ mua trung bình của một cửa hàng** khi được phân B thay A, mỗi cửa hàng có trọng số như nhau.

Khi **mọi cửa hàng có đúng 100 khách như ví dụ**, trung bình theo khách và trung bình tỷ lệ theo cửa hàng cho **cùng ước lượng điểm**. Khi số khách khác nhau mạnh giữa cửa hàng, hai estimand có thể **khác nhau**, nhất là nếu hiệu ứng B lớn ở cửa hàng nhỏ và nhỏ ở cửa hàng lớn.

**Chốt estimand trước:** nếu quyết định là thay quy trình cho **mỗi cửa hàng** và coi một cửa hàng là một đơn vị vận hành, estimand theo cửa hàng có thể phù hợp. Nếu muốn tính doanh thu tăng thêm trên **mọi khách** của toàn chuỗi, estimand theo khách hàng có thể phù hợp hơn. Cách trọng số, phân tích và diễn giải phải khớp với quyết định.

### 2.3. Điều kiện nhận diện nhân quả

Một **cluster randomized trial** có thể ước lượng tác động của **phân bổ B ở cấp cửa hàng** nếu:

- Randomizer phân cửa hàng A/B đúng quy tắc, đã đối soát trạng thái phân bổ và không mất cụm theo arm có chọn lọc;
- Cửa sổ kết quả, định nghĩa khách đủ điều kiện, đơn hàng hợp lệ và cách ghi nhận áp dụng như nhau cho A/B;
- Khách trong cùng cửa hàng có thể tương quan, nhưng **giữa các cửa hàng** được xem là độc lập hợp lý, hoặc phân tích phải xét sự phụ thuộc giữa cụm nếu còn;
- Không có **spillover** đáng kể giữa cửa hàng, hoặc thiết kế đã xử lý (ví dụ nhân viên luân chuyển hoặc khách mua ở nhiều cửa hàng);
- Việc loại khách/cửa hàng sau phân bổ và tỷ lệ không tuân thủ được xử lý phù hợp với estimand **intention-to-treat (ITT)**.

Randomization **không tự sửa** sai lệch do lỗi tracking, khách chuyển cửa hàng sau can thiệp, mất cả cửa hàng theo kết quả, hoặc khả năng không suy rộng sang khu vực khác.

## 3. ICC: khách trong cùng cụm giống nhau tới mức nào?

**Intracluster correlation coefficient (ICC)**, thường ký hiệu `\rho`, là một thước đo sự **tương quan giữa hai kết quả trong cùng cụm** ở mức mô hình. Với cách đơn giản:

\[
\rho=\operatorname{Corr}(Y_{ij},Y_{i'j}),\qquad i\ne i',
\]

trong đó hai khách thuộc **cùng một cửa hàng `j`**. Trong mô hình hoán đổi được (*exchangeable correlation*) đơn giản, giả sử mọi cặp khách cùng cửa hàng có tương quan bằng nhau và các cửa hàng độc lập với nhau.

Nếu `\rho=0`, mô hình cho rằng hai khách trong cùng cửa hàng **không tương quan tuyến tính**. Nếu `\rho>0`, khách của cùng cửa hàng có xu hướng cùng chuyển đổi hoặc cùng không chuyển đổi nhiều hơn kỳ vọng độc lập. Với chuyển đổi nhị phân, ICC có thể xuất phát từ sự khác nhau của **mức xác suất nền** giữa các cửa hàng.

**Ví dụ trực giác:** hai cửa hàng có cùng quy trình A nhưng một cửa hàng nằm gần khu dân cư, có nhân viên giỏi và nhiều khách trung thành; cửa hàng kia ít khách tiềm năng. Kết quả của hai khách cùng cửa hàng thường giống nhau **vì bối cảnh chung**, dù họ không tương tác trực tiếp.

### 3.1. Vì sao ICC nhỏ vẫn có thể làm sai số tăng lớn?

Mỗi cửa hàng có `m=100` khách. Giả sử ICC để **lập kế hoạch** là `\rho=0,04` (tương quan nội cụm 4%). Khi đó có `99` khách khác cùng cụm với mỗi khách.

Một công thức xấp xỉ cơ bản cho **design effect** khi kích thước cụm bằng nhau:

\[
\mathrm{DE}=1+(m-1)\rho.
\]

```text
m = 100 khách/cửa hàng, ρ = 0,04.
DE = 1 + (100−1)×0,04
   = 1 + 3,96
   = 4,96.
```

**Ý nghĩa:** với các giả định về tương quan hoán đổi được, cụm có kích thước bằng nhau và cùng cơ chế lấy mẫu, **phương sai** có thể lớn hơn khoảng `4,96` lần so với cách tính giả định từng khách độc lập.

**Sai số chuẩn** tăng theo căn bậc hai của phương sai:

\[
SE_{\mathrm{cluster,approx}}
\approx \sqrt{\mathrm{DE}}\times SE_{\mathrm{naive}},
\]

với `\sqrt{4,96}\approx2,227`. Không được nhân SE với chính `4,96`: **DE nhân phương sai, không nhân trực tiếp sai số chuẩn**.

### 3.2. Cỡ mẫu hiệu dụng

Nếu có `N` người trong thiết kế cụm, quy đổi minh họa:

\[
N_{\mathrm{eff}}\approx\frac{N}{\mathrm{DE}}.
\]

Với **2.000 khách mỗi arm** (20 cửa hàng × 100 khách), giả định `\rho=0,04`:

```text
N_eff mỗi arm ≈ 2.000 / 4,96
               ≈ 403,23 khách độc lập tương đương.
```

Điều đó **không có nghĩa** thử nghiệm đã đo chỉ 403 khách: dữ liệu thật vẫn có **2.000 khách mỗi arm**. `N_{\mathrm{eff}}` chỉ là một cách **minh họa mức mất thông tin do tương quan** trong một phép ước lượng cụ thể; nó không tự là bậc tự do hoặc mẫu số của mọi kiểm định.

**Giới hạn:** công thức DE này là **xấp xỉ**, thường dùng khi tỷ lệ arm, độ lớn cụm, ICC, cách trọng số và mô hình khá đều. Nó không tự xử lý khác biệt ICC giữa arm, trọng số cụm phức tạp, nhiều cấp lồng nhau hoặc cỡ cụm rất nhỏ.

## 4. Ví dụ số: 40 cửa hàng, hai quy trình, một KPI

**Bộ dữ liệu hoàn toàn giả định** để giảng dạy. Mỗi cửa hàng có **100 khách đủ điều kiện**, mỗi khách có đúng một kết quả mua `converted=1/0` trong một cửa sổ theo dõi được chốt trước. Các cửa hàng được ngẫu nhiên hóa vào A/B.

Có **20 cửa hàng riêng biệt mỗi arm**, tức 40 cửa hàng tổng cộng. Để người học tự tính phương sai **giữa cửa hàng**, bảng cho biết **số khách chuyển đổi trên 100 khách** trong từng cửa hàng.

**Chú ý:** cửa hàng `A01` và `B01` nằm cùng hàng **chỉ để trình bày gọn**; chúng **không phải cặp được ghép/matched**. Phân tích sau đây coi các cửa hàng **độc lập giữa hai arm**, không dùng paired t-test.

| Thứ tự | Cửa hàng A | Chuyển đổi/100 | Cửa hàng B | Chuyển đổi/100 |
|--:|:--|--:|:--|--:|
| 1 | A01 | **11** | B01 | **14** |
| 2 | A02 | **9** | B02 | **12** |
| 3 | A03 | **13** | B03 | **15** |
| 4 | A04 | **7** | B04 | **11** |
| 5 | A05 | **14** | B05 | **17** |
| 6 | A06 | **6** | B06 | **9** |
| 7 | A07 | **15** | B07 | **19** |
| 8 | A08 | **5** | B08 | **7** |
| 9 | A09 | **16** | B09 | **20** |
| 10 | A10 | **4** | B10 | **6** |
| 11 | A11 | **17** | B11 | **21** |
| 12 | A12 | **3** | B12 | **5** |
| 13 | A13 | **18** | B13 | **22** |
| 14 | A14 | **2** | B14 | **4** |
| 15 | A15 | **18** | B15 | **22** |
| 16 | A16 | **2** | B16 | **4** |
| 17 | A17 | **19** | B17 | **23** |
| 18 | A18 | **1** | B18 | **3** |
| 19 | A19 | **20** | B19 | **24** |
| 20 | A20 | **0** | B20 | **2** |
| **Tổng** | 20 cửa hàng | **200/2.000** | 20 cửa hàng | **260/2.000** |

### 4.1. Ước lượng điểm theo khách và theo cửa hàng

Tỷ lệ chuyển đổi gộp:

\[
\hat p_A=\frac{200}{2000}=0,10,\qquad
\hat p_B=\frac{260}{2000}=0,13.
\]

Chênh lệch:

\[
\hat\Delta=\hat p_B-\hat p_A
=0,13-0,10=0,03=+3\text{ điểm phần trăm}.
\]

Vì mỗi cửa hàng có đúng **100 khách**, trung bình **20 tỷ lệ cửa hàng** A cũng bằng **10%**, trung bình B bằng **13%**. Ước lượng điểm **+3 pp** trùng nhau dù lấy trung bình theo khách hay theo cửa hàng. Sự khác biệt quan trọng nằm ở **độ bất định và đơn vị thông tin độc lập**.

```text
Tổng cửa hàng = 20 A + 20 B = 40.
Tổng khách = 40 × 100 = 4.000.
Tổng chuyển đổi = 200 + 260 = 460.
Số không chuyển đổi = 4.000 − 460 = 3.540.
Uplift điểm = (260/2.000) − (200/2.000) = +3 pp.
```

Không được nói `260-200=60` nghĩa là B **gây thêm đúng 60 người mua** trong cùng một tập 2.000 người. Hai arm là hai nhóm cửa hàng khác nhau; tác động nhân quả trung bình được **ước lượng dựa trên thiết kế phân bổ**, không quan sát trực tiếp kết quả phản thực của cùng cửa hàng.

## 5. Cách tính SAI: coi 4.000 khách độc lập

Một phép phân tích A/B hai tỷ lệ thông thường (nhưng **không phù hợp với thiết kế phân theo cửa hàng** này) lấy:

\[
SE_{\mathrm{naive}}
=\sqrt{
\frac{\hat p_A(1-\hat p_A)}{2000}
+\frac{\hat p_B(1-\hat p_B)}{2000}
}.
\]

Thay số:

```text
SE_naive² = (0,10×0,90)/2.000 + (0,13×0,87)/2.000
          = 0,00004500 + 0,00005655
          = 0,00010155.

SE_naive = sqrt(0,00010155) ≈ 0,010077
         ≈ 1,008 điểm phần trăm.

CI Wald 95% (không xét cụm):
  0,03 ± 1,96 × 0,010077
  ≈ [0,01025; 0,04975]
  ≈ [+1,02; +4,98] điểm phần trăm.
```

Khoảng trên hoàn toàn nằm phía trên 0, **nhưng cách tính này giả định các khách độc lập**, trong khi đơn vị được random là cửa hàng và dữ liệu được dựng có dao động lớn giữa cửa hàng.

**Sai lầm không nằm ở tỷ lệ 10%, 13% hay chênh điểm +3 pp.** Sai lầm nằm ở việc **đánh giá sai độ bất định** khi coi nhiều khách trong một cửa hàng như những lần randomize riêng biệt — gọi là **pseudoreplication**.

## 6. Cách ước lượng gần đúng thứ nhất: điều chỉnh bằng ICC và design effect

Giữ **cùng 4.000 khách** và giả định ICC dùng cho kế hoạch/phân tích minh họa là `\rho=0,04`, kích thước cửa hàng `m=100`:

\[
\mathrm{DE}=1+(100-1)\times0,04=4,96.
\]

Giả sử ICC tương tự ở hai arm và điều kiện công thức DE phù hợp, có thể xấp xỉ:

\[
SE_{\mathrm{DE}}
\approx \sqrt{4,96}\times SE_{\mathrm{naive}}.
\]

```text
SE_DE ≈ sqrt(4,96) × 0,010077
      ≈ 0,022443
      ≈ 2,244 điểm phần trăm.

Khoảng normal 95% minh họa:
  0,03 ± 1,96 × 0,022443
  ≈ [−0,01399; +0,07399]
  ≈ [−1,40; +7,40] điểm phần trăm.
```

**Kết luận của ví dụ tính nhanh:** dùng phương sai có hiệu chỉnh cụm, khoảng đã **chứa 0**, khác hoàn toàn khoảng giả định khách độc lập. Bề rộng tăng do thông tin 4.000 khách **không tương đương** 4.000 đơn vị phân bổ độc lập.

**Đừng dùng khoảng normal này làm suy luận xác nhận cuối cùng khi chỉ có ít cụm.** Design effect nhân SE là phép **xấp xỉ**. Việc kiểm định/CI cuối cùng cần xét **số cụm, bậc tự do, cấu trúc cluster, dữ liệu cụm thực tế** và phương pháp phân tích đã đăng ký; mục 7 minh họa trực tiếp trên 40 cửa hàng.

### 6.1. Cách ICC liên hệ với phương sai giữa cửa hàng

Với dữ liệu nhị phân, nếu cụm cùng size `m` và giả định tương quan hoán đổi được:

\[
\operatorname{Var}(X_j)
\approx m p(1-p)\,[1+(m-1)\rho],
\]

trong đó `X_j` là **số người chuyển đổi** ở một cụm, `p` là tỷ lệ trung bình ở arm đó.

Với bảng cửa hàng, phương sai mẫu của số chuyển đổi giữa 20 cửa hàng là:

```text
Arm A: trung bình count = 10; s_A,count² ≈ 46,8421.
Arm B: trung bình count = 13; s_B,count² ≈ 58,2105.
```

Ta có thể minh họa một **ước lượng ICC theo moment**:

\[
\hat\rho_{\mathrm{MoM}}
\approx\frac{s^2_{X}/[m\hat p(1-\hat p)]-1}{m-1}.
\]

Thay số:

```text
A: ρ_hat ≈ [46,8421/(100×0,10×0,90) − 1]/99
         ≈ 0,04247.

B: ρ_hat ≈ [58,2105/(100×0,13×0,87) − 1]/99
         ≈ 0,04189.
```

Hai giá trị **xấp xỉ 0,042** gần ICC `0,04` dùng minh họa design effect. Điều này là đặc tính **có chủ ý của bộ số liệu sư phạm**, không phải bảo đảm dữ liệu thật sẽ cho ICC chính xác hoặc giống nhau giữa arm.

**Giới hạn của ước lượng ICC:** với số cụm nhỏ và kết quả nhị phân, ước lượng có thể không ổn định, thậm chí âm theo một số phương pháp ước lượng. Cụm không đều, mô hình phi tuyến, phân tầng, độ biến thiên nền hoặc các mức tương quan phức tạp cần phương pháp ICC thích hợp hơn. Không tự coi công thức MoM đơn giản là ước lượng chuẩn cho mọi dữ liệu sản xuất.

## 7. Cách ước lượng trực tiếp thứ hai: so 20 tỷ lệ cửa hàng mỗi arm

Ở đây số cửa hàng mỗi arm là **20**, size **100 khách/cửa hàng**, ta có thể xem **tỷ lệ chuyển đổi của từng cửa hàng** là 40 quan sát cấp cụm, rồi so hai nhóm bằng **Welch two-sample t-test**.

Đây là cách phân tích **cluster-level**, nhất quán với đơn vị randomization trong ví dụ. Các cửa hàng ở hai arm được coi là **độc lập** (không phải cặp), và phân tích này cho mỗi cửa hàng **trọng số như nhau**.

### 7.1. Tính phương sai mẫu từ bảng cửa hàng

Đặt `r_{Aj}=x_{Aj}/100`, `r_{Bj}=x_{Bj}/100`. Vì mỗi cửa hàng có 100 khách:

```text
Trung bình tỷ lệ A = 0,10.
Trung bình tỷ lệ B = 0,13.

Phương sai mẫu của tỷ lệ cửa hàng:
  s_A² = 46,842105/100² ≈ 0,00468421.
  s_B² = 58,210526/100² ≈ 0,00582105.
```

SE của chênh **trung bình tỷ lệ cửa hàng**:

\[
SE_{\mathrm{Welch}}
=\sqrt{\frac{s_A^2}{20}+\frac{s_B^2}{20}}.
\]

```text
SE_Welch = sqrt(0,00468421/20 + 0,00582105/20)
         ≈ 0,0229186
         ≈ 2,292 điểm phần trăm.

t = (0,13−0,10)/0,0229186 ≈ 1,309.
df_Welch ≈ 37,56.
p hai phía ≈ 0,198.
```

Bậc tự do Welch theo công thức Satterthwaite:

\[
\nu\approx
\frac{(s_A^2/k_A+s_B^2/k_B)^2}{
(s_A^2/k_A)^2/(k_A-1)+(s_B^2/k_B)^2/(k_B-1)
},
\]

với `k_A=k_B=20` là số **cửa hàng**, **không phải** số khách.

Khoảng tin cậy 95% dùng `t_{0,975,\nu}≈2,025`:

```text
CI = 0,03 ± 2,025 × 0,0229186
   ≈ [−0,0164; +0,0764]
   ≈ [−1,64; +7,64] điểm phần trăm.
```

Với kiểm định hai phía ở `\alpha=0,05`, p xấp xỉ `0,198` nên **không bác bỏ giả thuyết không** trong bài học. Điều này **không chứng minh B và A tương đương**. Khoảng vẫn bao gồm cả giảm chuyển đổi và mức tăng có thể đáng quan tâm về kinh doanh.

### 7.2. Vì sao kết quả này khác một chút so với DE?

| Cách phân tích cùng một bộ dữ liệu | SE của B−A | Khoảng hai phía 95% xấp xỉ | Điều phải nhớ |
|:--|--:|:--|:--|
| **Sai:** coi 4.000 khách độc lập | **1,008 pp** | **[+1,02; +4,98] pp** | Bỏ qua tương quan trong cửa hàng; quá lạc quan. |
| **Xấp xỉ DE**, ICC giả định 0,04, normal | **2,244 pp** | **[−1,40; +7,40] pp** | Công thức lập kế hoạch/minh họa; chưa dùng bậc tự do cụm. |
| **Cluster-level Welch** trên 40 cửa hàng | **2,292 pp** | **[−1,64; +7,64] pp** | Dùng phương sai quan sát giữa cụm và phân phối t với df ≈37,56. |

Sự khác biệt nhỏ giữa **2,244** và **2,292 pp** có nguyên nhân rõ: DE dùng **ICC giả định `0,04`** và công thức gần đúng, còn Welch dùng **phương sai thực tế giữa 40 cửa hàng** của bộ số liệu mẫu.

**Không được nhân SE Welch thêm `\sqrt{\mathrm{DE}}`** — nó đã tính trực tiếp biến thiên giữa cửa hàng. Làm như vậy sẽ **đếm hai lần tác động phụ thuộc**.

**Không nên khẳng định mọi cluster-level Welch test luôn là lựa chọn tốt nhất.** Với rất ít cụm, size không đều, randomization phân tầng/matched, cụm lồng nhiều cấp hoặc trọng số theo người, cần phương pháp phù hợp hơn như mô hình phân cấp, GEE, cluster-robust regression với small-sample correction, randomization inference hoặc phương pháp chuyên biệt.

## 8. Cỡ mẫu: cần bao nhiêu cửa hàng, không chỉ bao nhiêu khách?

### 8.1. Bước 1 — cỡ mẫu khi giả sử người dùng độc lập

Giả sử **trước nghiên cứu**, đội sản phẩm dự kiến:

- Tỷ lệ A nền: `p_A=10\%`;
- Mức tăng muốn có khả năng phát hiện (**MDE**): **+3 điểm phần trăm**, `p_B=13\%`;
- Kiểm định **hai phía**, `\alpha=0,05`;
- Power mục tiêu **80%**;
- Phân bổ cân bằng **1:1**;
- Kích thước cụm dự kiến **100 khách/cửa hàng**;
- ICC lập kế hoạch `\rho=0,04` (một giả định phải được kiểm tra độ nhạy).

Nếu từng khách **thực sự độc lập**, công thức xấp xỉ cho hai tỷ lệ:

\[
n_{\mathrm{ind}}\approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}\sqrt{p_A(1-p_A)+p_B(1-p_B)}
\right]^2
}{(p_B-p_A)^2},
\]

với `\bar p=(0,10+0,13)/2=0,115` và `1-\beta=0,80`.

```text
z_(0,975) ≈ 1,960.
z_(0,80)  ≈ 0,842.
p_bar = 0,115.

n_ind ≈ 1.773,98 người độc lập/arm
     → làm tròn lên 1.774 người/arm.
```

**Sai lầm:** thấy 20 cửa hàng × 100 khách = **2.000 khách/arm** rồi kết luận đã đủ power vì `2.000>1.774`. So sánh như vậy **quên ICC**.

### 8.2. Bước 2 — nhân phương sai thiết kế, quy về số cửa hàng

Với `m=100` và `\rho=0,04`:

\[
\mathrm{DE}=1+(m-1)\rho=4,96.
\]

Quy đổi sơ bộ:

```text
Số người cần nếu hiệu chỉnh DE:
  n_cluster ≈ 1.773,98 × 4,96
            ≈ 8.798,92 người/arm.

Nếu mỗi cửa hàng có 100 khách:
  số cửa hàng cần/arm ≈ 8.798,92 / 100
                      ≈ 87,99 cửa hàng
                      → làm tròn lên 88 cửa hàng/arm.

Tổng sơ bộ = 176 cửa hàng, khoảng 17.600 khách.
```

**So với kế hoạch có 20 cửa hàng/arm, đây là thiếu rất nhiều cụm.** Tăng số khách từ 100 lên 200 trong cùng 20 cửa hàng có thể cải thiện một phần độ chính xác, nhưng không thể thay thế hiệu quả bằng việc thêm các cửa hàng độc lập.

**Cảnh báo về 88 cửa hàng/arm:** đây chỉ là **ước tính sơ bộ dùng DE và công thức normal**. Để chốt cỡ mẫu cho cluster randomized trial, cần tính theo **số cụm, bậc tự do hữu hạn, phân bổ, biến thiên size, attrition của cả cụm, phân tầng và phương pháp phân tích**. Việc yêu cầu t tới hạn với ít cụm thường làm tăng số cụm cần có so với phép ước lượng sơ bộ; có thể dùng mô phỏng power theo thiết kế đã định.

### 8.3. Đầu tư vào thêm cửa hàng hay thêm khách?

Với `k` cụm trong một arm, mỗi cụm `m` khách:

\[
N_{\mathrm{eff}}\approx
\frac{km}{1+(m-1)\rho}.
\]

Giữ `k=20` cửa hàng và `\rho=0,04`:

| Khách/cửa hàng `m` | Khách/arm `km` | Design effect | `N_{\mathrm{eff}}` xấp xỉ |
|--:|--:|--:|--:|
| **25** | **500** | `1+24×0,04=1,96` | **255** |
| **100** | **2.000** | **4,96** | **403** |
| **200** | **4.000** | **8,96** | **446** |
| **500** | **10.000** | **20,96** | **477** |

Nếu tăng `m` rất lớn nhưng vẫn chỉ có 20 cửa hàng và `\rho>0` cố định:

\[
\lim_{m\to\infty}N_{\mathrm{eff}}=\frac{k}{\rho}
=\frac{20}{0,04}=500.
\]

Nghĩa là **thu thêm rất nhiều khách trong cùng 20 cửa hàng** có lợi ích thông tin giảm dần; trong mô hình xấp xỉ này, cỡ mẫu hiệu dụng dần tiến đến **500**, không thể tăng vô hạn. Khi muốn power tốt hơn, thường cần **thêm cụm độc lập** hoặc giảm biến thiên bằng thiết kế/phân tích đã chốt.

## 9. Cụm không đều kích thước: chỉ dùng m trung bình có thể chưa đủ

Trong dữ liệu thực, một cửa hàng có thể có 40 khách, cửa hàng khác có 400 khách. Nếu phân phối size không đều, một cửa hàng rất lớn có thể đóng góp nhiều khách nhưng **không tăng số đơn vị ngẫu nhiên hóa**.

Một công thức **xấp xỉ lập kế hoạch** khi size cụm biến thiên với trung bình `\bar m` và hệ số biến thiên `CV_m=SD(m)/\bar m`:

\[
\mathrm{DE}_{\mathrm{unequal}}
\approx 1+\big[(1+CV_m^2)\bar m-1\big]\rho.
\]

**Phạm vi áp dụng:** công thức minh họa cho một số cách lấy trung bình/trọng số và giả định mô hình đơn giản; không thay thế công thức chính xác theo estimand, cơ chế lấy mẫu và phương pháp phân tích của thiết kế cụ thể.

Giả sử:

```text
mean cluster size m_bar = 100.
CV_m = 0,50.
rho = 0,04.

DE_unequal ≈ 1 + [(1+0,50²)×100 − 1]×0,04
           = 1 + (125 − 1)×0,04
           = 1 + 4,96
           = 5,96.
```

So với DE **4,96** khi cửa hàng đều 100 khách, DE **5,96** lớn hơn. Với **2.000 khách/arm** giả định và các điều kiện công thức:

```text
N_eff ≈ 2.000 / 5,96 ≈ 336 khách độc lập tương đương/arm.
```

**Điểm đáng chú ý:** khi cỡ cụm không đều, **trung bình theo cửa hàng** và **trung bình theo khách** không còn bắt buộc trùng. Một mô hình chỉ lấy trung bình tỷ lệ của từng cửa hàng với trọng số 1 có thể trả lời câu hỏi khác với việc lấy tổng số chuyển đổi/tổng số khách hoặc dùng trọng số theo cluster size.

Không chỉ quyết định trọng số sau khi thấy nhóm nào thắng. Hãy **đăng ký estimand** và phương pháp từ đầu, báo kiểm tra độ nhạy khi cluster size liên quan đến outcome hoặc bị tác động bởi treatment.

### 9.1. Khi kích thước cụm bị tác động bởi can thiệp

Giả sử quy trình B khiến cửa hàng thu hút thêm khách, làm **số khách đủ điều kiện sau can thiệp** tăng. Nếu chỉ tính tỷ lệ chuyển đổi trong “khách thực đến cửa hàng”, mẫu số đã thay đổi do treatment. Khi đó:

- Tổng tác động lên **doanh thu/cửa hàng** có thể khác tác động lên **tỷ lệ mua của người đã bước vào**;
- Việc điều chỉnh/matching theo **size cụm sau can thiệp** có thể tạo bias;
- Một estimand theo khách phải nói rõ **tổng thể khách được xác định thế nào** trong cả hai thế giới phản thực.

Thiết kế có thể ưu tiên đo **lượt khách trên tổng thể cố định theo khu vực**, hoặc báo song song conversion, footfall, doanh thu/cửa hàng tùy mục tiêu. Không sử dụng “mỗi cửa hàng có 100 khách” như một giả định vô hình nếu chính B có thể làm thay đổi lượng khách.

## 10. Các phương pháp phân tích phù hợp với cụm

### 10.1. Phân tích trên một dòng mỗi cụm

Mỗi cửa hàng cho một tỷ lệ chuyển đổi `r_j=x_j/n_j` hoặc tổng outcome. Khi số khách/cửa hàng bằng nhau, có thể dùng:

- Hai trung bình tỷ lệ cửa hàng theo arm;
- **Welch t-test** khi phương sai giữa cụm có thể khác;
- Khoảng t với bậc tự do dựa trên **số cụm**;
- Điều chỉnh theo phân tầng/ngẫu nhiên hóa nếu thiết kế có stratification.

**Ưu điểm:** dễ kiểm tra, trực quan về đơn vị randomization. **Nhược điểm:** với size không đều, trọng số và estimand cần được xử lý cẩn thận; có thể khó tận dụng covariate ở cấp khách.

### 10.2. Hồi quy cá thể với sai số chuẩn theo cụm

Có thể dùng dữ liệu từng khách, hồi quy chuyển đổi lên `T_j` và covariate có trước treatment, nhưng tính **cluster-robust standard errors** theo `store_id`. Ví dụ:

\[
Y_{ij}=\alpha+\tau T_j+\varepsilon_{ij}.
\]

Trong mô hình tuyến tính cho kết quả nhị phân (*linear probability model*), `\tau` là chênh tỷ lệ dự báo theo treatment khi chưa có covariate. Với cụm size bằng nhau và chỉ có biến arm, hệ số điểm trùng **+3 pp** ở bài.

**Lưu ý:** cluster-robust SE không “tạo thêm cụm”, và 40 cụm vẫn là thông tin hữu hạn. Với ít cụm hoặc phân bổ rất mất cân đối, SE kiểu sandwich thường cần **small-sample correction**, `t` với bậc tự do theo cụm hoặc phương pháp như **CR2, wild cluster bootstrap** phù hợp.

Không phải mọi hàm `fit()` có đối số `robust=True` đều tự hiểu **cụm** là gì: phải truyền đúng **mã cửa hàng** và kiểm tra số cụm duy nhất.

### 10.3. GEE và mô hình đa mức

**Generalized estimating equations (GEE)** mô hình hóa trung bình outcome và cấu trúc tương quan làm việc trong cụm, có thể dùng robust covariance khi số cụm đủ lớn; nhưng hiệu chỉnh với ít cụm vẫn quan trọng.

**Mixed-effects / multilevel model** có thể dùng intercept ngẫu nhiên theo cửa hàng để mô tả phương sai giữa cụm, hiệu ứng theo vùng và phân phối khác biệt. Trong logistic mixed model, hệ số treatment thường ở thang **log-odds có điều kiện**, không trực tiếp là **chênh xác suất trung bình**; cần chuyển về estimand mong muốn khi báo kinh doanh.

**Khác biệt phương pháp không chỉ là gọi tên thư viện:**

| Phương pháp | Thang kết quả thường dùng | Điểm cần kiểm tra |
|:--|:--|:--|
| Cluster-level t-test | Tỷ lệ trung bình theo cửa hàng | Cỡ cụm, ghép cặp/phân tầng, số cụm, độ lệch và df. |
| OLS cá thể + cluster-robust SE | Chênh xác suất trong linear probability model | Cấp cụm chính xác, small-sample correction, treatment phân theo cụm. |
| GEE Binomial | Xác suất trung bình/marginal model | Working correlation, số cụm, robust SE, cấu trúc mẫu. |
| Logistic mixed effects | Odds/log-odds có điều kiện theo random effects | Định nghĩa estimand, ước lượng mô hình, chuyển xác suất, model fit. |
| Randomization inference | Phân phối thống kê dưới quy tắc gán thực tế | Đúng cơ chế ngẫu nhiên hóa, số cách phân bổ, null được kiểm định. |

Nếu cửa hàng được **ghép cặp trước phân bổ**, chênh giữa các cặp và randomization theo cặp khác với t-test hai mẫu độc lập. Không nên coi A01/B01 là “matched pair” chỉ vì cùng số thứ tự trong bảng sư phạm.

### 10.4. Nhiều mức phụ thuộc hoặc nhiều chiều cụm

Một khách có thể thuộc cùng cửa hàng **và** cùng hộ gia đình; cửa hàng lại thuộc cùng vùng; hoặc nhân viên bán hàng đi qua nhiều cửa hàng. Nếu còn tương quan giữa các cửa hàng trong cùng vùng, việc chỉ cluster theo cửa hàng có thể **chưa đủ**.

Cần mô tả **cấp phân bổ, lan truyền và nguồn phụ thuộc**; cân nhắc cluster theo đơn vị độc lập cao hơn, đa cấp hoặc multi-way clustering khi thiết kế phù hợp. Không chọn cấp cluster có **SE nhỏ nhất** sau khi thấy kết quả.

## 11. Python: tính từ bảng cửa hàng, không giả độc lập theo khách

Mã dưới đây **tự tạo đúng 40 cửa hàng** từ bảng mục 4. Mỗi arm có 20 cửa hàng, mỗi cửa hàng đúng 100 khách. Không cần đọc CSV ngoài; mã sử dụng `numpy`, `pandas` và `scipy`.

Đây là **mã để người học chạy** trong môi trường có thư viện phù hợp. **Chưa thực thi Python trong quá trình biên soạn bài**; các `assert` giúp người học kiểm tra lại số liệu và công thức.

```python
import numpy as np
import pandas as pd
from math import ceil, sqrt
from scipy import stats

# 1. Bộ dữ liệu nhóm tự chứa.
# Mỗi offset tạo HAI cửa hàng độc lập trong cùng arm:
# mức chuyển đổi = trung bình + offset và trung bình - offset.
a_offsets = np.array([1, 3, 4, 5, 6, 7, 8, 8, 9, 10])
b_offsets = np.array([1, 2, 4, 6, 7, 8, 9, 9, 10, 11])

a_counts = np.column_stack(
    [10 + a_offsets, 10 - a_offsets]
).reshape(-1)
b_counts = np.column_stack(
    [13 + b_offsets, 13 - b_offsets]
).reshape(-1)

stores = pd.DataFrame({
    "store_id": (
        [f"A{i:02d}" for i in range(1, 21)]
        + [f"B{i:02d}" for i in range(1, 21)]
    ),
    "assigned_arm": ["A"] * 20 + ["B"] * 20,
    "n": [100] * 40,
    "converted": np.r_[a_counts, b_counts],
})

assert stores["store_id"].is_unique
assert stores["n"].gt(0).all()
assert stores["converted"].between(0, stores["n"]).all()
assert stores.groupby("assigned_arm")["n"].sum().to_dict() == {
    "A": 2000, "B": 2000
}
assert stores.groupby("assigned_arm")["converted"].sum().to_dict() == {
    "A": 200, "B": 260
}
assert stores.groupby("assigned_arm")["store_id"].nunique().to_dict() == {
    "A": 20, "B": 20
}

stores["rate"] = stores["converted"] / stores["n"]
a = stores.loc[stores["assigned_arm"].eq("A"), "rate"].to_numpy()
b = stores.loc[stores["assigned_arm"].eq("B"), "rate"].to_numpy()

delta = float(b.mean() - a.mean())
assert np.isclose(a.mean(), 0.10)
assert np.isclose(b.mean(), 0.13)
assert np.isclose(delta, 0.03)

# 2. Cách SAI: coi 4.000 người như độc lập.
naive_se = sqrt(
    0.10 * 0.90 / 2000
    + 0.13 * 0.87 / 2000
)
naive_ci = (
    delta - stats.norm.ppf(0.975) * naive_se,
    delta + stats.norm.ppf(0.975) * naive_se,
)
assert np.isclose(naive_se, 0.0100772019926168)
assert naive_ci[0] > 0  # Dấu hiệu kết luận quá lạc quan.

# 3. Xấp xỉ design effect khi ICC giả định = 0,04.
rho_plan = 0.04
cluster_size = 100
design_effect = 1 + (cluster_size - 1) * rho_plan
de_se = naive_se * sqrt(design_effect)
de_ci = (
    delta - stats.norm.ppf(0.975) * de_se,
    delta + stats.norm.ppf(0.975) * de_se,
)
assert np.isclose(design_effect, 4.96)
assert np.isclose(2000/design_effect, 403.2258064516)
assert de_ci[0] < 0 < de_ci[1]

# 4. Cách trực tiếp theo CỬA HÀNG: Welch t-test
# trên 20 tỷ lệ cửa hàng A và 20 tỷ lệ cửa hàng B.
var_a, var_b = a.var(ddof=1), b.var(ddof=1)
se_welch = sqrt(var_a / len(a) + var_b / len(b))
v1, v2 = var_a/len(a), var_b/len(b)
welch_df = (v1 + v2)**2 / (
    v1**2/(len(a)-1) + v2**2/(len(b)-1)
)
t_stat = delta / se_welch
p_two = 2 * stats.t.sf(abs(t_stat), df=welch_df)
t_crit = stats.t.ppf(0.975, df=welch_df)
welch_ci = (
    delta - t_crit * se_welch,
    delta + t_crit * se_welch,
)

assert np.isclose(var_a, 46.8421052631579/10000)
assert np.isclose(var_b, 58.21052631578947/10000)
assert 0.0228 < se_welch < 0.0231
assert 1.30 < t_stat < 1.32
assert 37.4 < welch_df < 37.7
assert 0.19 < p_two < 0.21
assert welch_ci[0] < 0 < welch_ci[1]

# Kiểm tra cùng kết quả từ hàm scipy.
check = stats.ttest_ind(b, a, equal_var=False)
assert np.isclose(check.statistic, t_stat)
assert np.isclose(check.pvalue, p_two)

# 5. ICC method-of-moments minh họa cho cụm size = 100.
var_count_a = a_counts.var(ddof=1)
var_count_b = b_counts.var(ddof=1)
rho_a = (
    var_count_a / (cluster_size*0.10*0.90) - 1
) / (cluster_size - 1)
rho_b = (
    var_count_b / (cluster_size*0.13*0.87) - 1
) / (cluster_size - 1)
assert 0.041 < rho_a < 0.044
assert 0.041 < rho_b < 0.044

# 6. Cỡ mẫu sơ bộ: tính cho cá thể độc lập rồi nhân DE.
p_a, p_b = 0.10, 0.13
p_bar = (p_a + p_b) / 2
alpha, power = 0.05, 0.80
n_ind = (
    stats.norm.ppf(1-alpha/2) * sqrt(2*p_bar*(1-p_bar))
    + stats.norm.ppf(power) * sqrt(
        p_a*(1-p_a) + p_b*(1-p_b)
    )
)**2 / (p_b-p_a)**2

n_cluster_equivalent = n_ind * design_effect
stores_per_arm_approx = ceil(n_cluster_equivalent / cluster_size)
assert 1773 < n_ind < 1775
assert stores_per_arm_approx == 88

print(stores.head(6))
print(f"Uplift: {delta*100:.2f} pp")
print(f"Naive SE: {naive_se*100:.3f} pp, CI: {np.array(naive_ci)*100}")
print(f"DE SE: {de_se*100:.3f} pp, CI: {np.array(de_ci)*100}")
print(f"Welch SE: {se_welch*100:.3f} pp, CI: {np.array(welch_ci)*100}")
print(f"Welch t={t_stat:.3f}, df={welch_df:.2f}, p={p_two:.3f}")
print(f"ICC theo moment: A={rho_a:.4f}, B={rho_b:.4f}")
print(f"Số cửa hàng sơ bộ/arm cho power 80%: {stores_per_arm_approx}")
```

### 11.1. Hồi quy từng người với SE theo store_id (minh họa mở rộng)

Để thấy rõ vấn đề **sai cấp SE**, có thể tạo **dữ liệu nhị phân giả lập** từ số chuyển đổi mỗi cửa hàng, rồi so OLS thông thường với OLS **cluster-robust**. Đoạn này nối tiếp các biến `stores` của mã trên:

```python
import statsmodels.api as sm

person_rows = []
for row in stores.itertuples(index=False):
    # Mỗi cửa hàng được tạo đúng n dòng (n=100).
    # Đây là cách mở rộng bảng tổng hợp sư phạm,
    # KHÔNG khôi phục dữ liệu khách hàng thật.
    outcomes = np.r_[
        np.ones(int(row.converted), dtype=int),
        np.zeros(int(row.n - row.converted), dtype=int),
    ]
    person_rows.append(pd.DataFrame({
        "store_id": row.store_id,
        "B": int(row.assigned_arm == "B"),
        "converted": outcomes,
    }))

people = pd.concat(person_rows, ignore_index=True)
assert len(people) == 4000
assert people["store_id"].nunique() == 40
assert int(people["converted"].sum()) == 460

X = sm.add_constant(people[["B"]], has_constant="add")
model = sm.OLS(people["converted"], X)
naive_ols = model.fit()
cluster_ols = model.fit(
    cov_type="cluster",
    cov_kwds={"groups": people["store_id"]}
)

assert np.isclose(naive_ols.params["B"], 0.03)
assert np.isclose(cluster_ols.params["B"], 0.03)
assert cluster_ols.bse["B"] > naive_ols.bse["B"]

print("Naive OLS SE:", naive_ols.bse["B"])
print("Cluster-robust OLS SE:", cluster_ols.bse["B"])
print("Số cụm phân biệt:", people["store_id"].nunique())
```

**Lưu ý:** đây là phép **minh họa tác động của cách ước lượng covariance** trên dữ liệu giả lập, không phải phân tích dữ liệu sản xuất. Giá trị SE từ robust OLS có thể **không trùng** hoàn toàn SE Welch do hiệu chỉnh hữu hạn mẫu và các hệ số cộng; không được tự áp cùng ngưỡng normal nếu số cụm ít. Với mô hình nhị phân và mục tiêu suy luận sâu, cần chọn phương pháp và cách tính CI phù hợp.

### 11.2. Vì sao không kiểm định tất cả 4.000 dòng bằng t-test cá thể?

`ttest_ind(people_B, people_A)` mặc định coi mọi dòng **độc lập**, tức bỏ qua việc **100 khách/cửa hàng chia sẻ cùng treatment và bối cảnh**. Nó có thể cho p nhỏ mà không có đủ bằng chứng ở cấp 40 đơn vị randomization. Muốn dùng dữ liệu cá thể, vẫn phải chỉ ra **cấp cluster đúng** trong variance estimator hoặc model.

## 12. R cơ bản: Welch t-test theo cửa hàng và tính DE

Đoạn R sau tái tạo số liệu từ mục 4 bằng **base R**:

```r
# Mỗi offset tạo hai cửa hàng (trung bình+offset, trung bình-offset).
a_offset <- c(1, 3, 4, 5, 6, 7, 8, 8, 9, 10)
b_offset <- c(1, 2, 4, 6, 7, 8, 9, 9, 10, 11)
a_count <- as.vector(rbind(10+a_offset, 10-a_offset))
b_count <- as.vector(rbind(13+b_offset, 13-b_offset))

stores <- data.frame(
  store_id = c(sprintf("A%02d", 1:20),
               sprintf("B%02d", 1:20)),
  assigned_arm = c(rep("A", 20), rep("B", 20)),
  n = rep(100, 40),
  converted = c(a_count, b_count)
)
stores$rate <- stores$converted / stores$n

stopifnot(
  nrow(stores) == 40,
  !anyDuplicated(stores$store_id),
  sum(stores$n) == 4000,
  sum(stores$converted) == 460,
  sum(a_count) == 200,
  sum(b_count) == 260
)

a <- subset(stores, assigned_arm=="A")$rate
b <- subset(stores, assigned_arm=="B")$rate
delta <- mean(b)-mean(a)
stopifnot(abs(delta-0.03) < 1e-12)

# Cách độc lập sai về SE.
naive_se <- sqrt(0.10*0.90/2000 + 0.13*0.87/2000)

# Design effect xấp xỉ với ICC giả định 0,04.
rho <- 0.04
de <- 1 + (100-1)*rho
de_se <- naive_se*sqrt(de)
stopifnot(abs(de-4.96) < 1e-12)

# Welch test ở cấp CỬA HÀNG; B-A.
res <- t.test(b, a, var.equal=FALSE, conf.level=0.95)
stopifnot(
  abs(unname(res$estimate[1]-res$estimate[2])-0.03) < 1e-12,
  abs(unname(res$statistic)-1.3089793) < 1e-5,
  unname(res$parameter) > 37.4,
  unname(res$parameter) < 37.7,
  res$p.value > 0.19,
  res$p.value < 0.21,
  res$conf.int[1] < 0,
  res$conf.int[2] > 0
)

# ICC MoM trên dữ liệu nhị phân và size cụm 100.
rho_a <- (var(a_count)/(100*0.10*0.90)-1)/99
rho_b <- (var(b_count)/(100*0.13*0.87)-1)/99
stopifnot(rho_a > 0.041, rho_a < 0.044)
stopifnot(rho_b > 0.041, rho_b < 0.044)

# Cỡ mẫu gần đúng, hai phía alpha=0,05 và power=80%.
z_alpha <- qnorm(0.975)
z_power <- qnorm(0.80)
p_a <- 0.10
p_b <- 0.13
p_bar <- (p_a+p_b)/2
n_ind <- (
  z_alpha*sqrt(2*p_bar*(1-p_bar)) +
  z_power*sqrt(p_a*(1-p_a)+p_b*(1-p_b))
)^2 / (p_b-p_a)^2
stores_needed <- ceiling(n_ind*de/100)
stopifnot(n_ind > 1773, n_ind < 1775)
stopifnot(stores_needed == 88)

cat("Chênh trung bình cửa hàng:", delta, "\n")
cat("Naive SE:", naive_se, "DE SE:", de_se, "\n")
cat("Welch t:", res$statistic, "df:", res$parameter,
    "p:", res$p.value, "\n")
cat("CI Welch:", res$conf.int[1:2], "\n")
cat("ICC A/B:", rho_a, rho_b, "\n")
cat("Số cửa hàng sơ bộ mỗi arm:", stores_needed, "\n")
```

**Cách đọc `t.test`:** phần `estimate` trả **hai trung bình của hai nhóm**, không tự là uplift. Gọi `t.test(b,a)` nên dấu chênh là **B − A**; đổi thứ tự đối số sẽ đổi dấu `t` và `CI`. Không được lấy `var.equal=TRUE` chỉ vì hai arm có cùng số cửa hàng: phương sai giữa cửa hàng có thể khác nhau.

## 13. Điều chỉnh theo phân tầng và dữ liệu trước can thiệp

### 13.1. Ghép cặp hoặc phân tầng trước randomization

Nếu 40 cửa hàng khác nhau về quy mô, vùng, tỷ lệ chuyển đổi nền, nhóm có thể:

- Phân tầng cửa hàng theo **vùng hoặc loại cửa hàng** rồi random A/B trong từng tầng;
- Ghép các cửa hàng tương tự bằng **dữ liệu trước can thiệp**, sau đó random mỗi cặp;
- Dùng mô hình điều chỉnh biến trước can thiệp để giảm biến thiên **giữa cụm**;
- Với số cụm nhỏ, xem xét **randomization inference** đúng cơ chế phân bổ để hỗ trợ suy luận.

Khi đã ghép cặp cửa hàng trước phân bổ, phải **phân tích dựa trên cặp** theo thiết kế; không dùng Welch hai mẫu không ghép từ bảng ví dụ nếu cặp thực sự tồn tại. Ngược lại, việc hai cửa hàng có tên gần giống hoặc cùng thứ tự **không biến chúng thành cặp ngẫu nhiên**.

### 13.2. Baseline mạnh có thể cải thiện power, nhưng không miễn phí

Nếu cửa hàng có lịch sử tỷ lệ chuyển đổi ổn định trước thử nghiệm, điều chỉnh theo baseline có thể giảm phương sai của hiệu ứng B/A. Tuy nhiên:

- Chỉ dùng dữ liệu **trước can thiệp** cho biến cân bằng/điều chỉnh chính;
- Kiểm tra phương pháp SE đúng với cluster randomization;
- Không chọn biến/mô hình chỉ vì chúng tạo p-value nhỏ sau khi xem kết quả;
- Đánh giá biến động giữa cửa hàng theo thời gian, mùa vụ và thay đổi chính sách khác.

**CUPED** hoặc ANCOVA có thể hữu ích trong những điều kiện phù hợp, nhưng việc giảm phương sai phải được **ước lượng/kiểm chứng theo thiết kế**, không tự lấy tỷ lệ giảm từ một thử nghiệm khác để hứa về power.

### 13.3. Kiểm tra SRM ở cấp cụm trước

Nếu randomizer đặt **20 cửa hàng A và 20 cửa hàng B**, hãy kiểm tra **số cửa hàng được gán**, không chỉ kiểm tra tổng số khách. Trong ví dụ:

```text
Assignment cụm: 20 cửa hàng A, 20 cửa hàng B.
Số khách: 2.000 A, 2.000 B (bằng nhau do size cụm đều).
```

Trong thiết kế thực tế, nếu A có 20 cửa hàng nhưng tổng 5.000 khách, B có 20 cửa hàng nhưng tổng 3.000 khách, số khách 5.000/3.000 **không tự chứng minh SRM ở randomizer**. Cửa hàng có thể có quy mô khác nhau. Cần đối soát **tỷ lệ phân bổ cụm theo cơ chế thực**, quy tắc eligibility và ảnh hưởng treatment lên số khách; không cố cưỡng ép tỷ lệ khách 50/50 khi unit random là cửa hàng.

## 14. Rủi ro và lỗi thường gặp trong cluster randomized trials

| Lỗi hoặc dấu hiệu | Hệ quả | Cách khắc phục |
|:--|:--|:--|
| Lấy 4.000 khách làm 4.000 đơn vị random | **Pseudoreplication**, SE quá nhỏ. | Nhận diện 40 cửa hàng là đơn vị phân bổ và tính phương sai theo cụm. |
| Nhân trực tiếp SE với DE | SE bị phóng đại quá mức vì DE là hệ số **phương sai**. | Dùng `SE_{\mathrm{adj}}\approx SE_{\mathrm{naive}}\sqrt{\mathrm{DE}}`. |
| Dùng ICC=0 mặc định | Có thể thiếu cỡ mẫu nghiêm trọng. | Ước lượng hoặc lập kịch bản ICC từ dữ liệu phù hợp, báo độ nhạy. |
| Coi số khách tăng gấp đôi là power tăng gấp đôi | Thông tin trong cùng cửa hàng có **lợi ích giảm dần**. | Tính số cụm cần, không chỉ tổng người. |
| Sau khi dùng Welch theo cửa hàng, còn nhân thêm DE | **Đếm hai lần tương quan cụm**. | Chọn một phương pháp variance thích hợp, hiểu công thức. |
| Chỉ 3–5 cửa hàng/arm nhưng dùng normal z như hàng nghìn quan sát độc lập | Sai bậc tự do, CI quá hẹp và p không đáng tin. | Small-sample correction, randomization inference hoặc thiết kế nhiều cụm hơn. |
| Cửa hàng có quy mô quá khác nhau nhưng áp trung bình đơn giản | Có thể ước lượng **cluster-average** thay vì **customer-average** ngoài ý muốn. | Chốt estimand, trọng số và phương pháp từ đầu. |
| Random theo cửa hàng nhưng một nhân viên làm cả A và B | Spillover/contamination, estimand không như thiết kế. | Kiểm tra luân chuyển, random theo đơn vị cao hơn khi phù hợp. |
| Chuyển khách giữa cửa hàng và phân nhóm lại theo nơi mua | Chọn cụm **sau treatment**, có thể tạo bias. | Giữ assignment gốc cho ITT, theo dõi chuyển cụm. |
| Loại cửa hàng có kết quả kém sau phân bổ | Selection bias và làm mất lợi ích ngẫu nhiên hóa. | Giữ cụm theo gán ban đầu; xử lý missing theo kế hoạch. |
| Chỉ báo p-value mà không báo số cụm | Người đọc không thể đánh giá độ chính xác. | Báo `k_A,k_B`, kích thước cụm, ICC/DE, CI và df/phương pháp. |
| Không phân biệt thay đổi về khách và về cửa hàng | Kết quả khó chuyển thành quyết định ROI. | Định nghĩa customer-/cluster-average estimand và giả định rollout. |
| Chọn cấp cluster theo SE nhỏ nhất | Tăng rủi ro báo cáo kết quả tùy tiện. | Chọn cấp theo **cơ chế randomization và phụ thuộc**, ghi trước. |
| Chỉ có một cửa hàng/cụm ở mỗi arm | Không thể ước lượng đáng tin biến thiên giữa cửa hàng theo cách thông thường. | Thiết kế đủ cụm, không bù bằng hàng triệu khách trong một cửa hàng. |

### 14.1. Khi không nên tin một khoảng tin cậy “rất đẹp”

Giả sử báo cáo ghi **B tăng +3 pp, CI [+1,02; +4,98] pp**, nhưng chỉ nhắc “N=4.000” và không nói random theo 40 cửa hàng. Khoảng ấy được tính theo mô hình khách độc lập và có thể làm người đọc tin hiệu quả rõ ràng hơn thực tế.

Báo cáo đúng phải nêu:

> Thử nghiệm ngẫu nhiên theo **40 cửa hàng** (20 cửa hàng mỗi arm), mỗi cửa hàng có 100 khách đủ điều kiện. Tỷ lệ chuyển đổi A là 10%, B là 13% (chênh **+3 pp**). Phân tích trên tỷ lệ của từng cửa hàng bằng Welch t-test cho sai số chuẩn khoảng **2,29 pp**, khoảng 95% xấp xỉ **[−1,64; +7,64] pp** và p hai phía khoảng **0,20**. Dữ liệu còn tương thích với cả tác động âm nhỏ và tác động dương đáng kể. Cần cân nhắc cỡ mẫu cụm, giả định phụ thuộc, chi phí và rủi ro trước khi quyết định triển khai.

**Chưa bác bỏ `H_0`** không có nghĩa “B không tác động”. Và một chênh +3 pp không chứng minh tác động nhân quả đã được xác định chính xác: độ bất định giữa cửa hàng cần được đưa vào khuyến nghị.

## 15. Quy trình triển khai phân tích cluster randomized A/B

1. **Viết giả thuyết kinh doanh:** nếu thay quy trình A bằng B trên cửa hàng, KPI nào cải thiện, giá trị bao nhiêu và tác hại nào không thể chấp nhận?
2. **Xác định đơn vị can thiệp và randomization:** người, cửa hàng, lớp học, bệnh viện, vùng hay cụm theo thời gian?
3. **Chốt estimand:** trung bình trên cửa hàng hay trên khách; ITT theo cụm gán hay tác động thực nhận?
4. **Chốt dữ liệu và grain:** một khách có thể có nhiều giao dịch, một cửa hàng nhiều khách, một nhân viên nhiều cửa hàng; tránh nhân dòng.
5. **Khám phá dữ liệu trước can thiệp:** tỷ lệ nền, độ biến thiên giữa cửa hàng, kích thước cụm và ICC/nguồn phụ thuộc.
6. **Thiết kế cỡ mẫu với DE và số cụm:** dùng nhiều kịch bản ICC, size không đều, attrition của **cả cửa hàng**, mức α/power và MDE.
7. **Random và kiểm tra tính hợp lệ:** assignment cụm, SRM theo cơ chế randomizer, phân tầng/ghép cặp, contamination giữa cụm.
8. **Giám sát outcome và missing:** mỗi khách có đủ cửa sổ theo dõi, đo đồng nhất giữa A/B, không loại cửa hàng theo kết quả.
9. **Phân tích theo thiết kế:** cluster summary, regression cluster-robust, GEE/mixed effects hoặc randomization inference thích hợp.
10. **Báo hiệu ứng và độ bất định:** uplift, CI, p-value, số cụm, phân bố size, cách ước lượng SE, ICC/DE và kịch bản nhạy cảm.
11. **Chuyển thành quyết định:** tính doanh thu/biên đóng góp, chi phí triển khai, khả năng suy rộng theo quy mô cửa hàng và guardrails.
12. **Lưu và tái chạy:** snapshot phân bổ, ID cụm, dữ liệu người, phiên bản mã, giả định ICC/power và phương pháp phân tích đã chốt.

## 16. Bài tập tự kiểm tra

**Tình huống độc lập với ví dụ 40 cửa hàng:** một mạng lưới phòng khám muốn thử **tin nhắn nhắc tái khám B** so với thông báo hiện hành A. Để tránh nhân viên lẫn quy trình trong cùng địa điểm, nhóm phân ngẫu nhiên **16 phòng khám**, **8 phòng khám A** và **8 phòng khám B**. Trong kỳ thử nghiệm, mỗi phòng khám có **50 người đủ điều kiện** với biến kết quả nhị phân `returned=1/0` (quay lại trong cửa sổ đo đã chốt). Dữ liệu tổng hợp **không có số đếm từng phòng khám**, chỉ có tổng theo arm:

| Arm | Phòng khám | Người đủ điều kiện | Người quay lại |
|:--|--:|--:|--:|
| A | **8** | **400** | **80** |
| B | **8** | **400** | **104** |

Các **giả định lập kế hoạch/minh họa**, không phải ICC thực đo từ bảng:

- ICC giả định `\rho=0,06` ở hai arm;
- `m=50` người/phòng khám, các cụm size bằng nhau;
- Muốn xem **xấp xỉ SE/CI theo design effect** bằng công thức normal và đối chiếu với kết quả **sai** nếu coi 800 người độc lập;
- Trong bài tính cỡ mẫu sau, mục tiêu `\alpha=0,05` hai phía, power **80%** để phát hiện chênh **+6 pp** từ nền 20% lên 26%.

**Hãy tự làm trước khi xem đáp án:**

1. Có bao nhiêu **đơn vị ngẫu nhiên hóa**? Có bao nhiêu người ở mỗi arm và toàn thử nghiệm?
2. Tính tỷ lệ quay lại A/B và uplift theo **điểm phần trăm**, không nhầm với tăng trưởng tương đối.
3. Tính `SE_{\mathrm{naive}}` theo công thức hai tỷ lệ độc lập, **CI Wald 95%** và giải thích vì sao không nên dùng nó để kết luận nhân quả trong thiết kế này.
4. Với `m=50`, `\rho=0,06`, tính `\mathrm{DE}` và `N_{\mathrm{eff}}` mỗi arm. Nhân SE naive với yếu tố nào?
5. Tính **SE và CI 95% xấp xỉ theo DE**; có bao gồm 0 không?
6. Dùng công thức `n_{\mathrm{ind}}` cho hai tỷ lệ 20%/26% ở `\alpha=5\%`, power 80%; ước lượng **số phòng khám mỗi arm** cần nếu giữ 50 người/phòng khám và ICC=0,06. Vì sao đây chưa phải số cụm cuối cùng?
7. Tại sao từ bảng tổng hợp **80/400 và 104/400** chưa thể tính chính xác **Welch SE trên 8 tỷ lệ phòng khám mỗi arm**? Cần bổ sung dữ liệu gì?
8. Nếu một phòng khám B có 80 người còn một phòng khám A chỉ có 20 người, estimand và công thức kế hoạch nào cần xem lại?

### 16.1. Đáp án tự đối chiếu

**1. Đơn vị và số lượng:**

```text
Randomization unit = phòng khám, không phải từng người.
8 phòng khám/arm × 2 arm = 16 cụm độc lập theo thiết kế.
8 phòng khám/arm × 50 người = 400 người/arm.
Tổng = 800 người.
```

**2. Uplift:**

```text
A = 80/400 = 20%.
B = 104/400 = 26%.
Uplift tuyệt đối = 26% − 20% = +6 điểm phần trăm.
Uplift tương đối = 6%/20% = +30%.
```

**3. Cách naive (SAI về phụ thuộc):**

```text
SE_naive = sqrt(0,20×0,80/400 + 0,26×0,74/400)
         = sqrt(0,000400 + 0,000481)
         ≈ 0,029682 = 2,968 pp.

CI Wald normal 95% naive:
  0,06 ± 1,96×0,029682
  ≈ [+0,18; +11,82] pp.
```

Khoảng này **không xét** khách cùng phòng khám có xu hướng tương tự nhau và chỉ có **16 đơn vị randomize**; dùng nó để tuyên bố tác động là **quá lạc quan** dưới ICC giả định của bài.

**4. DE và cỡ mẫu hiệu dụng:**

```text
DE = 1 + (50−1)×0,06 = 1 + 2,94 = 3,94.
N_eff/arm ≈ 400/3,94 ≈ 101,52 người độc lập tương đương.
SE phải nhân sqrt(3,94) ≈ 1,985, KHÔNG nhân 3,94.
```

**5. Xấp xỉ theo DE:**

```text
SE_DE = 0,029682 × sqrt(3,94)
      ≈ 0,058916 = 5,892 pp.

CI normal 95% minh họa:
  0,06 ± 1,96×0,058916
  ≈ [−0,0555; +0,1755]
  ≈ [−5,55; +17,55] pp.
```

Khoảng **bao gồm 0**. Nhưng vì mỗi arm chỉ có **8 phòng khám**, một phân tích chính thức cần xử lý bậc tự do cụm, thiết kế phân bổ, trọng số và phương sai **thực tế giữa phòng khám**, không dùng CI normal này như kiểm định chuẩn xác nhận.

**6. Cỡ mẫu sơ bộ:**

Với hai tỷ lệ 20% và 26%, công thức hai tỷ lệ độc lập hai phía cho:

```text
n_ind ≈ 771,06 người độc lập/arm.
N quy đổi cụm ≈ 771,06 × 3,94 ≈ 3.038 người/arm.
Số phòng khám cần/arm ≈ 3.038/50 ≈ 60,76
                    → 61 phòng khám/arm.
```

Đây là **ước tính planning chưa cộng hiệu chỉnh bậc tự do**, tổn thất cả cụm, size không đều hoặc ICC thực khác giả định. Trước khi duyệt thiết kế cần **power calculation/simulation theo cluster randomized trial** và xem có đủ phòng khám khả dụng hay không.

**7. Thiếu biến thiên giữa cụm:** từ tổng 80/400 và 104/400 không thể biết hai arm có các phòng khám **gần như giống nhau** hay có phòng khám rất cao/rất thấp. Muốn tính Welch SE cần **số người và số quay lại của từng phòng khám**, rồi tạo **8 tỷ lệ phòng khám A và 8 tỷ lệ phòng khám B**; tính phương sai mẫu giữa phòng khám và kiểm định với bậc tự do theo cụm.

**8. Size không đều:** cần xem `CV_m` và phân phối size, lựa chọn **ước lượng theo người hay theo phòng khám**, công thức DE có size không đều, trọng số và phương pháp SE phù hợp. Không dùng trung bình đơn giản từ các phòng khám có size 20 và 80 rồi gọi đó là tỷ lệ trên toàn bộ khách hàng nếu estimand cần trung bình theo người.

### 16.2. Python ngắn để tự kiểm tra số học

```python
from math import sqrt, ceil
from scipy.stats import norm

p_a, p_b = 80/400, 104/400
delta = p_b-p_a
m = 50
rho = 0.06
de = 1+(m-1)*rho

naive_se = sqrt(p_a*(1-p_a)/400 + p_b*(1-p_b)/400)
cluster_se_approx = naive_se*sqrt(de)
ci_naive = (delta-1.96*naive_se, delta+1.96*naive_se)
ci_de = (delta-1.96*cluster_se_approx,
         delta+1.96*cluster_se_approx)

z_alpha = norm.ppf(0.975)
z_power = norm.ppf(0.80)
p_bar = (p_a+p_b)/2
n_ind = (
    z_alpha*sqrt(2*p_bar*(1-p_bar))
    + z_power*sqrt(p_a*(1-p_a)+p_b*(1-p_b))
)**2/delta**2
clinic_per_arm = ceil(n_ind*de/m)

assert abs(delta-0.06) < 1e-12
assert abs(de-3.94) < 1e-12
assert 0.0296 < naive_se < 0.0298
assert 0.0588 < cluster_se_approx < 0.0591
assert ci_naive[0] > 0
assert ci_de[0] < 0 < ci_de[1]
assert 770 < n_ind < 772
assert clinic_per_arm == 61

print("Naive CI pp:", [100*x for x in ci_naive])
print("DE CI pp:", [100*x for x in ci_de])
print("Cụm/arm sơ bộ:", clinic_per_arm)
```

## 17. Checklist trước khi kết luận thử nghiệm theo cụm

- [ ] Đã xác định **cấp randomization, cấp đo outcome và cấp phụ thuộc**, không gọi mọi dòng là quan sát độc lập.
- [ ] Đã chốt **ITT theo cụm được gán**, tổng thể mục tiêu và estimand **trung bình theo cửa hàng hay theo khách**.
- [ ] Đã kiểm tra **ID cụm duy nhất, số khách/cụm, dữ liệu trùng, outcome chưa hoàn tất và gán arm sai**.
- [ ] Đã báo số **cụm độc lập mỗi arm**, không chỉ tổng số người.
- [ ] Đã kiểm tra **cơ chế randomization, SRM theo cụm**, phân tầng/ghép cặp, spillover và noncompliance.
- [ ] Đã lập **ICC giả định từ dữ liệu hợp lý**, kiểm tra độ nhạy theo nhiều mức `\rho` trước khi chốt cỡ mẫu.
- [ ] Đã phân biệt **DE nhân phương sai** với **`\sqrt{DE}` nhân sai số chuẩn** và không hiệu chỉnh cụm hai lần.
- [ ] Đã tính **cỡ mẫu theo số cụm**, power, df hữu hạn mẫu, cluster attrition và kích thước cụm không đều.
- [ ] Đã chọn **phương pháp variance phù hợp** (cluster summary, cluster robust, GEE/multilevel, randomization inference) theo thiết kế.
- [ ] Đã kiểm tra **số cụm ít**, cluster sizes không đều và các cấp phụ thuộc cao hơn, không tự dùng normal z cho mọi trường hợp.
- [ ] Đã báo **ước lượng điểm, SE/CI, p-value, hiệu ứng kinh doanh và guardrails** trên thang dễ hiểu.
- [ ] Đã lưu snapshot dữ liệu, phân bổ cụm, mô hình, công thức DE/ICC, các giả định, mã và kết quả độ nhạy để **tái lập/kiểm toán**.

**Ghi nhớ:** Khi A/B được phân ở cấp cửa hàng, trường học hoặc bệnh viện, **nhiều người trong cùng cụm không tương đương nhiều lần ngẫu nhiên hóa độc lập**. ICC dù nhỏ vẫn có thể làm phương sai lớn nếu mỗi cụm có nhiều người. Hãy tính đúng **design effect, sai số chuẩn theo cụm và số cụm cần tuyển**, chốt estimand và trọng số trước phân tích, rồi báo kết quả với **độ bất định ở cấp randomization**. Đó là điều kiện quan trọng để DATA_ANALYTICS đưa ra kết luận thử nghiệm và khuyến nghị kinh doanh có căn cứ.
