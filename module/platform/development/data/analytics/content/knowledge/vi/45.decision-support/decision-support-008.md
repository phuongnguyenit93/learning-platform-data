# Đánh giá giá trị của việc thu thập thêm thông tin

> **Ý tưởng trung tâm:** Trước khi đề xuất thêm khảo sát, dashboard, thí nghiệm hay dữ liệu bên ngoài, hãy trả lời: **“Khi biết kết quả, chúng ta sẽ đổi quyết định nào?”** Thông tin có giá trị kinh tế nếu nó giúp chọn hành động tốt hơn trong những tình huống không chắc chắn; **độ chính xác của dự báo, số lượng mẫu và số biểu đồ không tự là giá trị của thông tin**. Cần so lợi ích quyết định kỳ vọng **trước và sau khi có tín hiệu**, trừ đi **chi phí tiền, thời gian, độ trễ, rủi ro và chi phí cơ hội** để quyết định có nên thu thập hay không.

Bài thuộc chương **Hỗ trợ quyết định** trong module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng **Python hoặc R** để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra **khuyến nghị có căn cứ**. Bài này tập trung vào **Value of Information (VOI)**, gồm giá trị thông tin hoàn hảo (**EVPI**), giá trị thông tin từ mẫu hoặc tín hiệu không hoàn hảo (**EVSI**) và giá trị **ròng** sau chi phí thu thập.

**Lưu ý dữ liệu:** Tất cả xác suất, khoản tiền, giá trị triển khai, thông số kiểm tra, trường hợp vận hành và kết quả phép tính trong bài là **tình huống tổng hợp giả định để học**, không phải dữ liệu thực của doanh nghiệp. Mã Python/R/SQL là mã thực hành minh họa **chưa được chạy trong bước biên soạn**; chỉ nêu số đã tính được bằng đại số hoặc từ bảng giả định, không tự điền các kết quả ngẫu nhiên của mô phỏng.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phát biểu quyết định dưới dạng **các hành động**, **trạng thái không chắc chắn**, **xác suất** và **payoff/utility**, thay vì dừng ở câu “cần thêm dữ liệu”.
2. Phân biệt **giá trị của việc ra quyết định hiện tại**, **expected value with perfect information**, **EVPI**, **expected value with sample information**, **EVSI** và **expected net benefit of sampling**.
3. Tính EVPI/EVSI bằng bảng số nhỏ, **đúng thứ tự quan sát tín hiệu trước rồi mới quyết định**.
4. Dùng **định lý Bayes** cập nhật xác suất khi kết quả nghiên cứu/kiểm tra chỉ đúng một phần.
5. Rút ra **ngưỡng xác suất làm đổi hành động**, nhận ra tín hiệu đôi khi không giúp ích dù cải thiện khả năng dự báo.
6. Tính **giá tối đa hợp lý để mua thông tin** theo các giả định hiện có, phân biệt chi phí direct/indirect và **delay**.
7. Phân biệt **information value** với **giá trị của việc triển khai can thiệp** và với **tác động nhân quả** của chiến dịch hoặc thử nghiệm.
8. Viết mã **Python/pandas/NumPy**, R và SQL để tính bảng trạng thái–tín hiệu–quyết định và kiểm tra tổng xác suất.
9. Thực hiện **sensitivity/scenario analysis**, đánh giá tính hiệu chuẩn của tín hiệu, selection bias, model uncertainty và rủi ro triển khai.
10. Chuẩn bị một **quy tắc go/no-go**, checklist, bản ghi quyết định có thể kiểm toán và bài tập tự luyện.

## 2. Bắt đầu từ một quyết định, không phải một phương pháp

**Bối cảnh giả định:** Một ứng dụng kết nối người tìm nhà thuê cân nhắc **triển khai rộng một bước đặt lịch/đặt thuê mới** trong một kỳ kinh doanh đã chốt. Doanh nghiệp có thể:
- **`a_1` – Launch:** triển khai tính năng mới.
- **`a_0` – Keep:** giữ quy trình hiện tại trong kỳ đó.

Lợi ích của launch phụ thuộc **trạng thái thị trường** mà ta không quan sát được chắc chắn trước khi ra quyết định:
- **`H` – Nhu cầu phù hợp cao:** nếu launch, lợi ích **ròng** so với keep là **+120 triệu VND**.
- **`L` – Nhu cầu phù hợp thấp:** nếu launch, lợi ích ròng so với keep là **−40 triệu VND**.
- Keep luôn có payoff chênh lệch **0**, vì **làm mốc so sánh**.

Theo đánh giá ban đầu của nhóm giả định, `P(H)=0.40`, `P(L)=0.60`. Các khoản payoff **đã gồm chi phí triển khai thường lệ** trong kỳ, **chưa gồm** chi phí riêng của việc nghiên cứu/thu thập thông tin. `H,L` là **hai trạng thái tổng hợp**, không phải nhãn khách hàng cá nhân.

### 2.1. Hợp đồng quyết định phải viết thành lời

| Thành phần | Quy ước minh họa |
|---|---|
| Đơn vị quyết định | **Một quyết định launch/keep** cho **một kỳ kế hoạch**, không phải từng người dùng |
| Hành động | `launch` và `keep` |
| Trạng thái ẩn | `H` hoặc `L`, loại trừ nhau và bao phủ mọi khả năng **theo mô hình** |
| Prior | `P(H)=0.40`, `P(L)=0.60` |
| Payoff | Triệu VND **lợi ích chênh so với keep**, cộng hoặc trừ |
| Quy tắc chọn | **Tối đa hóa expected monetary payoff**, giả định **trung lập rủi ro** |
| Cửa sổ quyết định | Một kỳ cố định, thông tin phải đến **trước** khi ra quyết định |
| Thu thập có thể chọn | Một phép kiểm `T` cho kết quả **positive/negative**, có độ tin cậy hữu hạn |
| Thời điểm chi phí | Trả cho phép kiểm trước quyết định, chi phí **không phụ thuộc kết quả** theo bài |
| Phạm vi | Chỉ mô hình minh họa H/L, không cộng các ví dụ độc lập về sau |

Mỗi giả định đều có thể thay đổi kết quả. Trong thực tế cần làm rõ **payoff đã tính doanh thu hay contribution margin**, tác động lên đối tác/chủ nhà, rủi ro pháp lý, khả năng rollback, giới hạn vốn, các nhóm người dùng bị ảnh hưởng và **ai sở hữu quyết định**.

## 3. Ma trận payoff và quyết định khi chưa thu thập thêm dữ liệu

| Hành động | Trạng thái `H`, xác suất 40% | Trạng thái `L`, xác suất 60% | Expected payoff |
|---|---:|---:|---:|
| **Launch** | **+120** | **−40** | **+24** |
| **Keep** | **0** | **0** | **0** |

<small>Đơn vị mọi ô payoff: **triệu VND trong cùng kỳ**, so với Keep.</small>

Kỳ vọng hành động `a` khi **chưa nhận tín hiệu**:

\[
EV(a)=\sum_{s\in\{H,L\}}P(s)\,U(a,s).
\]

Với Launch:

\[
\begin{aligned}
EV(\mathrm{launch})
&=0.40(120)+0.60(-40)\\
&=48-24\\
&=\boxed{24\text{ triệu VND}}.
\end{aligned}
\]

Với Keep, `EV(\mathrm{keep})=0`. Vì `24>0`, theo **quy tắc trung lập rủi ro**:

\[
a^*_{\mathrm{current}}=\mathrm{launch},
\quad
V_{\mathrm{current}}=\max(24,0)=\boxed{24}.
\]

**Điều này không có nghĩa launch chắc chắn lời:** nếu `L` xảy ra, lỗ chênh lệch là 40 triệu VND. Quyết định có expected payoff cao nhất **không bảo đảm outcome tốt ở từng trạng thái**.

### 3.1. Thứ tự đúng khi so các chính sách

Không dùng `\max` **bên trong** tổng theo trạng thái khi chưa biết trạng thái! Nếu chưa quan sát H/L, doanh nghiệp phải chọn **một hành động** trước:

\[
\boxed{
V_{\mathrm{current}}
=\max_a\sum_s P(s)U(a,s)
}
\]

khác với:

\[
\sum_s P(s)\max_a U(a,s),
\]

biểu thức thứ hai giả định ta **biết trạng thái rồi mới chọn hành động** và là **bài toán có thông tin hoàn hảo**.

## 4. Thông tin hoàn hảo và EVPI: mức trần của việc biết thêm

Giả sử có “người báo tin” biết chắc `H` hay `L` **trước quyết định**, không sai, không chậm và chưa tính chi phí:
- Nếu `H`: chọn Launch, nhận `+120` thay vì Keep `0`.
- Nếu `L`: chọn Keep, nhận `0` thay vì Launch `−40`.

\[
\begin{aligned}
V_{\mathrm{perfect}}
&=\sum_sP(s)\max_a U(a,s)\\
&=0.40\max(120,0)+0.60\max(-40,0)\\
&=0.40(120)+0.60(0)\\
&=\boxed{48\text{ triệu VND}}.
\end{aligned}
\]

**Expected Value of Perfect Information**:

\[
\boxed{
EVPI=V_{\mathrm{perfect}}-V_{\mathrm{current}}
=48-24=\boxed{24\text{ triệu VND}}
}
\]

**Diễn giải:** Nếu mô hình đúng và mục tiêu là expected monetary payoff, biết chính xác H/L ngay trước quyết định có giá trị **thêm tối đa 24 triệu VND** so với chính sách hiện tại. **Đó không phải giá trị 48 triệu**: 48 là **giá trị toàn bộ quyết định với perfect information**; 24 là **phần giá trị tăng thêm do biết trạng thái**.

**EVPI không phải doanh thu chắc chắn**, cũng không phải ngân sách nghiên cứu mặc định. Nó chỉ là một **mức trần theo chính mô hình payoff/prior/horizon này**. Nếu payoff, prior, thời gian hoặc ràng buộc thay đổi, phải tính lại EVPI.

## 5. Một nguồn thông tin không hoàn hảo: phép kiểm `T`

Thay vì biết chắc H/L, nhóm giả định có thể chạy một **phép kiểm nhanh về nhu cầu** trước ngày quyết định, cho một trong hai kết quả:
- **`+` – Positive:** tín hiệu nhu cầu phù hợp cao.
- **`−` – Negative:** tín hiệu nhu cầu phù hợp thấp.

Giả sử test có khả năng phân biệt đã được kiểm chứng ở nhóm/điều kiện tương đương:

\[
P(+\mid H)=0.80,\qquad P(+\mid L)=0.30.
\]

Suy ra:

\[
P(-\mid H)=0.20,\qquad P(-\mid L)=0.70.
\]

| Trạng thái thực | `T=+` | `T=−` | Tổng |
|---|---:|---:|---:|
| `H` | 0,80 | 0,20 | 1,00 |
| `L` | 0,30 | 0,70 | 1,00 |

**Đừng nhầm `P(+\mid H)` với `P(H\mid +)`.** Số 80% là **khả năng test dương tính nếu thực sự H**, không phải xác suất H khi đã thấy test dương.

### 5.1. Phân phối chung của trạng thái và tín hiệu

Ta tính `P(s,T)=P(s)P(T\mid s)`:

| Joint probability | `T=+` | `T=−` | Tổng theo trạng thái |
|---|---:|---:|---:|
| `H` | `0.40×0.80=\mathbf{0.32}` | `0.40×0.20=\mathbf{0.08}` | **0,40** |
| `L` | `0.60×0.30=\mathbf{0.18}` | `0.60×0.70=\mathbf{0.42}` | **0,60** |
| **Tổng theo tín hiệu** | **0,50** | **0,50** | **1,00** |

\[
P(+)=0.32+0.18=\boxed{0.50},\quad
P(-)=0.08+0.42=\boxed{0.50}.
\]

Trong toàn bộ các kỳ giả định, test positive **không có nghĩa** một nửa dân số ở trạng thái H; tỷ lệ H prior vẫn 40%.

## 6. Cập nhật xác suất sau tín hiệu bằng Bayes

**Nếu positive:**

\[
P(H\mid +)=\frac{P(+\mid H)P(H)}{P(+)}
=\frac{0.80(0.40)}{0.50}
=\boxed{0.64}.
\]

\[
P(L\mid +)=1-0.64=\boxed{0.36}.
\]

**Nếu negative:**

\[
P(H\mid -)=\frac{P(-\mid H)P(H)}{P(-)}
=\frac{0.20(0.40)}{0.50}
=\boxed{0.16}.
\]

\[
P(L\mid -)=1-0.16=\boxed{0.84}.
\]

| Biết gì tại thời điểm quyết định? | `P(H\mid\text{thông tin})` | `P(L\mid\text{thông tin})` |
|---|---:|---:|
| **Chưa test** | **0,40** | **0,60** |
| **Test positive** | **0,64** | **0,36** |
| **Test negative** | **0,16** | **0,84** |

**Không gọi posterior là “tỷ lệ conversion của khách hàng”.** Đây là **niềm tin về trạng thái H/L của cả kỳ quyết định** trong một mô hình hai trạng thái, không phải xác suất cá nhân có booking.

### 6.1. Điều kiện Bayes cần kiểm trong thực tế

- Likelihood `P(T\mid s)` được ước lượng trên một population **tương đồng** với nơi sẽ quyết định?
- `T` có được thu trước quyết định, không leak từ outcome tương lai?
- Nguồn tín hiệu và dữ liệu payoff có dùng **cùng định nghĩa H/L**?
- Pilot sample có bị **selection bias**, bot, thiếu tracking hoặc tỷ lệ consent không?
- Liệu chính việc **chạy test** có gây thay đổi hành vi/công nghệ, làm payoff tương lai đổi?

Những xác suất trong bài là **giả định cho phép tính**. Trong đời thực phải nêu khoảng bất định và kiểm hiệu chuẩn, không mặc định chúng đã được xác nhận.

## 7. Chính sách tối ưu sau khi thấy từng tín hiệu

Sau **test positive**, expected payoff nếu Launch:

\[
EV(\mathrm{launch}\mid+)
=0.64(120)+0.36(-40)
=76.8-14.4
=\boxed{62.4}.
\]

Keep = 0, nên chọn **Launch**.

Sau **test negative**:

\[
EV(\mathrm{launch}\mid-)
=0.16(120)+0.84(-40)
=19.2-33.6
=\boxed{-14.4}.
\]

Keep = 0, nên chọn **Keep**.

| Tín hiệu | Xác suất tín hiệu | EV Launch | EV Keep | Hành động tối ưu | Giá trị sau lựa chọn |
|---|---:|---:|---:|---|---:|
| **Positive** | 0,50 | **+62,4** | 0 | **Launch** | **62,4** |
| **Negative** | 0,50 | **−14,4** | 0 | **Keep** | **0** |

Đơn vị EV và giá trị cuối: **triệu VND**. Giá trị test ở đây **chưa trừ phí mua thông tin**.

### 7.1. Cây quyết định theo đúng thứ tự sự kiện

```mermaid
flowchart TD
  A["Trước quyết định: chọn không test hoặc test"] --> B["Không test"]
  A --> C["Test: trả phí riêng, nhận tín hiệu"]
  B --> D["Launch ngay: EV = +24"]
  C --> E{"Quan sát T"}
  E -->|"+, xác suất 0,50"| F["Posterior P(H|+) = 0,64"]
  E -->|"−, xác suất 0,50"| G["Posterior P(H|−) = 0,16"]
  F --> H["Launch: EV conditional +62,4"]
  G --> I["Keep: EV conditional 0"]
  H --> J["EV trước phí của test-policy = 31,2"]
  I --> J
```

**Không** tính `P(+)\,EV(\mathrm{launch}\mid+) + P(-)\,EV(\mathrm{launch}\mid-)` rồi gọi chính sách tối ưu: công thức đó sẽ launch ở cả positive lẫn negative, tức **không dùng thông tin để đổi hành động**.

## 8. EVSI: thông tin không hoàn hảo đáng giá bao nhiêu?

**Expected value with sample information** (trước phí test):

\[
\begin{aligned}
V_{\mathrm{sample}}
&=\sum_{t\in\{+,-\}}P(t)\max_a E[U(a,S)\mid T=t]\\
&=0.50\max(62.4,0)+0.50\max(-14.4,0)\\
&=0.50(62.4)+0.50(0)\\
&=\boxed{31.2\text{ triệu VND}}.
\end{aligned}
\]

**Expected Value of Sample Information**:

\[
\boxed{
EVSI=V_{\mathrm{sample}}-V_{\mathrm{current}}
=31.2-24
=\boxed{7.2\text{ triệu VND}}.
}
\]

**Diễn giải:** Nếu test có độ nhạy/false positive như đã nêu và không làm đổi business payoff/horizon, thông tin test giúp doanh nghiệp **tăng expected payoff thêm 7,2 triệu VND trước chi phí thu thập**.

**Kiểm giới hạn:**

\[
\boxed{0\le EVSI=7.2\le EVPI=24}
\]

Khi tín hiệu **có thể bỏ qua miễn phí**, thông tin miễn phí không làm giảm giá trị của chính sách tối ưu vì ta luôn có thể chọn hành động cũ. Độ lớn tăng thêm **không được vượt thông tin hoàn hảo** trong cùng mô hình payoff/prior, không tính chi phí và không làm biến đổi quá trình quyết định.

### 8.1. Một cách tính khác bằng joint probabilities

Chính sách “positive → launch, negative → keep” có expected payoff:

\[
\begin{aligned}
V_{\mathrm{sample}}
&=P(H,+)(+120)+P(L,+)(-40)\\
&\quad+P(H,-)(0)+P(L,-)(0)\\
&=0.32(120)+0.18(-40)\\
&=38.4-7.2
=\boxed{31.2}.
\end{aligned}
\]

Con số **7,2 ở hạng `0.18(-40)=-7.2`** là **phần lỗ từ tín hiệu dương tính giả** trong bảng payoff; nó tình cờ bằng EVSI **7,2** do dữ kiện ví dụ, **không phải một đồng nhất thức toán học**. EVSI phải tính bằng **chênh giá trị hai chính sách**, không đọc từ một ô tổn thất.

## 9. Giá trị ròng: so VOI với chi phí test, độ trễ và cơ hội bị lỡ

Giả sử chi phí tiền cho test là **5 triệu VND**, được trả **dù kết quả positive hay negative**, trước khi quyết định.

\[
V_{\mathrm{sample,net}}
=31.2-5=\boxed{26.2}.
\]

So với Launch ngay không test:

\[
\mathrm{Incremental\ Net\ Value}
=26.2-24
=\boxed{2.2\text{ triệu VND}}.
\]

**Quy tắc ở giả định này:** Vì `5<EVSI=7.2`, test có **expected net benefit dương 2,2 triệu VND**; **nên thu thập thông tin** theo kỳ vọng tiền tệ, miễn là test đến kịp và không có điều kiện ràng buộc khác. Đây **không phải dự báo lời chắc chắn** sau test.

| Chi phí thu thập (**triệu VND**) | Giá trị có test sau phí | Giá trị tăng thêm so với Launch ngay | Quyết định trung lập rủi ro |
|---|---:|---:|---|
| **0** | **31,2** | **+7,2** | Test |
| **5** | **26,2** | **+2,2** | Test |
| **7,2** | **24,0** | **0,0** | Hòa về EV; cân nhắc chi phí khác |
| **8** | **23,2** | **−0,8** | **Không test** |

Với mô hình và mục tiêu này, **mức phí tối đa** người ra quyết định có thể sẵn sàng trả cho **test cụ thể này** là **7,2 triệu VND**, **không phải 24 triệu**: 24 là mức trần cho **thông tin hoàn hảo**.

### 9.1. Chi phí không chỉ là phí nhà cung cấp

Tổng chi phí cần xét có thể gồm:
- phí khảo sát/thu thập, nhân lực, công cụ, bảo vệ dữ liệu, đánh giá an toàn;
- thời gian chờ test dẫn đến lỡ doanh thu, hết quota/đối tác, mất cửa sổ marketing;
- thiệt hại nếu test phơi khách ra trải nghiệm không tốt; chi phí rollback;
- rủi ro đối tác, logistics, tuân thủ và quyền riêng tư;
- mức độ đáng tin của tín hiệu, tỉ lệ phản hồi và khả năng tái sử dụng data.

**Ví dụ thêm, tính độc lập với phí 5 ở hàng trên:** Nếu test phí **5** nhưng chờ test gây thêm **4 triệu VND mất cơ hội chắc chắn**, tổng chi phí là **9** trong cùng kỳ, thì `9>EVSI=7.2` → **không test** theo mô hình tuyến tính hiện tại. Đừng cộng chi phí trễ hai lần nếu nó **đã nằm trong payoff của chính sách test**.

### 9.2. Giá trị kỳ vọng khác khả năng triển khai thực tế

Ngay cả khi EVSI dương, có thể **không test** nếu:
- Dữ liệu test tới **sau** hạn ra quyết định;
- Một phần khách bị tác động mà không có quyền hoặc rủi ro riêng tư không chấp nhận được;
- Chính sách chỉ được phép Launch hoặc Keep **trước** khi test xong theo hợp đồng;
- Tham số test trên population khác biệt nghiêm trọng;
- Ngân sách/rủi ro đặt ràng buộc không được phép rút gọn thành EV trung bình.

Ngược lại, **đôi khi vẫn cần thu thập thông tin dù EVSI tiền tệ bằng 0**, nếu mục tiêu còn có nghĩa vụ tuân thủ, an toàn hoặc công bằng vốn **không thể thay bằng một con số payoff tiền tệ**. Khi đó cần nêu tiêu chí quyết định khác và tính lại utility/ràng buộc.

## 10. Ngưỡng xác suất khiến doanh nghiệp đổi hành động

Một cách kiểm tra quan trọng: **Thông tin sẽ làm thay đổi hành động không?**

Gọi `q=P(H\mid\text{thông tin hiện có})`. Expected payoff của Launch:

\[
\begin{aligned}
EV(\mathrm{launch}\mid q)
&=q(120)+(1-q)(-40)\\
&=120q-40+40q\\
&=\boxed{160q-40}.
\end{aligned}
\]

Keep có payoff bằng 0. Vậy:

\[
\begin{cases}
\mathrm{Launch}, & q>40/160=\boxed{0.25},\\
\mathrm{Keep}, & q<0.25,\\
\mathrm{Hòa\ theo\ EV}, & q=0.25.
\end{cases}
\]

| Thông tin | `q=P(H\mid\cdot)` | `160q-40` | Quyết định |
|---|---:|---:|---|
| Prior | **0,40** | **+24,0** | Launch |
| Test positive | **0,64** | **+62,4** | Launch |
| Test negative | **0,16** | **−14,4** | **Keep** |
| Ngưỡng đổi hành động | **0,25** | **0,0** | Cần tie-break policy |

**Thông tin làm thay đổi niềm tin nhưng không đổi hành động vẫn có thể có EVSI bằng 0.** Chỉ dự báo H/L tốt hơn không đủ: cần xác suất hậu nghiệm vượt qua **ranh giới hành động** ở ít nhất một phần tín hiệu.

### 10.1. Tình huống hòa theo kỳ vọng

Ở `q=0.25`, Launch và Keep cùng expected payoff 0 nhưng **rủi ro phân bố khác nhau**. Doanh nghiệp có thể có tie-break `keep` vì tránh mất vốn/ảnh hưởng khách, hoặc `launch` nếu lợi ích phi tiền tệ quan trọng. Phải ghi quy tắc từ trước, không chọn hậu nghiệm cho hợp kết quả kỳ vọng.

### 10.2. Threshold khác ngưỡng kiểm định thống kê

`q=0.25` là **ngưỡng quyết định từ payoff**, **không phải `p\text{-value}=0.05`** hay xác suất “mô hình đúng”. Nếu payoff thay, threshold thay; nếu chi phí Launch tăng từ 40 lên giá trị khác, phải tính lại. Việc quyết định có nên mua test dựa trên **EVSI so với phí**, không chỉ “posterior > 0.5”.

## 11. Expected Regret: một phép kiểm chéo EVPI và EVSI

**Regret** khi chọn `a` ở trạng thái `s` bằng payoff tốt nhất **nếu biết `s`** trừ payoff thực của `a`:

\[
R(a,s)=\max_b U(b,s)-U(a,s).
\]

| Hành động | Regret nếu `H` | Regret nếu `L` |
|---|---:|---:|
| **Launch** | `120-120=0` | `0-(-40)=40` |
| **Keep** | `120-0=120` | `0-0=0` |

**Chính sách không test:** luôn Launch; kỳ vọng regret:

\[
E[R]_{\mathrm{current}}
=0.40(0)+0.60(40)
=\boxed{24}.
\]

**Chính sách có test:** positive → Launch, negative → Keep:
- Dương tính giả ở `L`: `P(L,+)=0.18`, regret mỗi lần `40` → **7,2** triệu kỳ vọng.
- Âm tính giả ở `H`: `P(H,-)=0.08`, regret mỗi lần `120` → **9,6** triệu kỳ vọng.

\[
E[R]_{\mathrm{sample}}
=0.18(40)+0.08(120)
=7.2+9.6
=\boxed{16.8}.
\]

Như vậy:

\[
E[R]_{\mathrm{current}}-E[R]_{\mathrm{sample}}
=24-16.8=\boxed{7.2}=EVSI.
\]

**Hai phép kiểm độc lập về cách lập bảng đều nhất quán:** EVPI = expected regret của chính sách hiện tại so với policy biết hoàn toàn trạng thái; EVSI = expected regret **giảm được** sau tín hiệu, khi tính cùng trạng thái và payoff.

**Regret không phải lỗ kế toán thực tế:** regret có thể 120 khi Keep trong H, dù Keep tạo 0 VND chênh lệch; đó là **giá trị cơ hội bỏ lỡ** so với hành động tốt nhất trong trạng thái H.

## 12. Khi test cải thiện phân loại nhưng EVSI bằng 0

Giữ prior và payoff **của tình huống chính**, nhưng thay chất lượng test thành một phương án **yếu hơn, độc lập để so sánh**:

\[
P(+\mid H)=0.60,\quad P(+\mid L)=0.30.
\]

Joint probabilities:
- `P(H,+)=0.4(0.6)=0.24`;
- `P(L,+)=0.6(0.3)=0.18`, nên `P(+)=0.42`.
- `P(H,-)=0.4(0.4)=0.16`;
- `P(L,-)=0.6(0.7)=0.42`, nên `P(-)=0.58`.

\[
P(H\mid +)=0.24/0.42\approx\boxed{0.5714}.
\]

\[
P(H\mid -)=0.16/0.58\approx\boxed{0.2759}.
\]

Cả hai posterior **đều lớn hơn ngưỡng 0,25**, nên hành động tối ưu **luôn Launch**, bất kể tín hiệu. Vì thế:

\[
V_{\mathrm{sample,weak}}=V_{\mathrm{current}}=24
\quad\Longrightarrow\quad
\boxed{EVSI_{\mathrm{weak}}=0}.
\]

Dù test phân biệt H và L theo một mức nhất định (0,60 khác 0,30), **không có giá trị thay đổi hành động** ở prior/payoff này. Nếu test tốn bất cứ phí dương nào, chính sách test có expected value ròng **thấp hơn** không test.

### 12.1. Một test tốt hơn trong cùng điều kiện

Xét test giả định khác có `P(+\mid H)=0.90` và `P(+\mid L)=0.10`, giữ `P(H)=0.4`:

- `P(H,+)=0.4(0.9)=0.36`.
- `P(L,+)=0.6(0.1)=0.06`.
- Positive → Launch; negative → Keep vì posterior negative `P(H\mid-)=0.04/(0.04+0.54)\approx0.069<0.25`.

Giá trị chính sách trước phí:

\[
V_{\mathrm{sample,strong}}
=0.36(120)+0.06(-40)
=43.2-2.4
=\boxed{40.8}.
\]

\[
\boxed{EVSI_{\mathrm{strong}}=40.8-24=16.8}.
\]

**Vẫn nhỏ hơn EVPI=24**. “Test có accuracy cao hơn” không thể thay câu hỏi quan trọng: với chi phí và payoff thực tế, nó **có đổi lựa chọn đủ nhiều để đáng mua không?**

### 12.2. Nếu test hoàn toàn không phân biệt

Khi `P(+\mid H)=P(+\mid L)`, tín hiệu **độc lập với trạng thái** dưới mô hình. Posterior sau mọi kết quả có xác suất dương **bằng prior**, không đổi chính sách, vì vậy **EVSI=0**, bất kể test có thể trả positive/negative thường xuyên.

## 13. Prior thay đổi thì giá trị test cũng thay đổi

Một sai lầm phổ biến là giữ nguyên EVSI như “giá niêm yết” của nguồn dữ liệu. EVSI **phụ thuộc** vào prior, payoff và thời điểm quyết định.

Giữ payoff `+120/-40` và chất lượng test gốc `0.80/0.30`, nhưng thay **prior như một kịch bản riêng**:

### 13.1. Nếu `P(H)=0.20`

Không test: expected payoff Launch `0.2(120)+0.8(-40)=24-32=-8`, nên **Keep** với payoff 0.

Test positive:
- `P(H,+)=0.20(0.80)=0.16`.
- `P(L,+)=0.80(0.30)=0.24`.
- Posterior positive `P(H\mid+)=0.16/(0.16+0.24)=0.40` → Launch.

Test negative:
- `P(H,-)=0.04`; `P(L,-)=0.56`.
- Posterior negative `0.04/0.60\approx0.0667` → Keep.

Giá trị chính sách test trước phí:

\[
V_{\mathrm{sample,p=0.20}}
=0.16(120)+0.24(-40)
=19.2-9.6=\boxed{9.6}.
\]

Vì giá trị không test là 0:

\[
\boxed{EVSI_{p=0.20}=9.6}.
\]

### 13.2. Nếu `P(H)=0.80`

Không test: Launch có expected payoff `0.8(120)+0.2(-40)=96-8=88`.

Sau test negative:

\[
P(H\mid-)=\frac{0.8(0.2)}{0.8(0.2)+0.2(0.7)}
=\frac{0.16}{0.30}\approx\boxed{0.5333}.
\]

Posterior vẫn lớn hơn `0.25`; positive cũng lớn hơn ngưỡng, nên **luôn Launch**. EVSI test gốc ở prior `0.80` bằng **0** (chưa phí).

| `P(H)` | Hành động nếu không test | Giá trị hiện tại | Giá trị test trước phí | EVSI |
|---|---|---:|---:|---:|
| **0,20** | Keep | **0** | **9,6** | **9,6** |
| **0,40** (kịch bản chính) | Launch | **24** | **31,2** | **7,2** |
| **0,80** | Launch | **88** | **88** | **0** |

**Không cộng** các giá trị của ba hàng: chúng là **ba kịch bản prior thay thế nhau**, không phải ba nhóm dự án hay ba kỳ giao dịch.

## 14. Quy tắc ra quyết định dưới bất định nhiều loại

Trong bài, decision-maker tối đa expected monetary payoff. Trong tổ chức thật, “giá trị tốt nhất” có thể phải xét:
- **Vốn tối đa có thể mất** và thanh khoản trong trạng thái xấu;
- **Khả năng rollback** sau khi launch;
- **SLA, hợp đồng, nghĩa vụ người dùng và rủi ro uy tín**;
- **Công bằng giữa nhóm**, hiệu ứng lan tỏa lên chủ nhà/khách;
- **Lợi ích dài hạn** của học hỏi, tái sử dụng hạ tầng hoặc dữ liệu;
- **Tính không chắc chắn của prior, payoff và độ tin cậy test**.

### 14.1. Từ tiền kỳ vọng sang utility không tuyến tính

Một người ra quyết định rất ngại rủi ro có thể không chọn Launch ở prior `0.40` dù `EV=+24`, vì mất 40 triệu trong trạng thái `L` không chấp nhận được. Khi đó cần mô hình **utility của outcomes** thay vì tiền tuyến tính:

\[
V_{\mathrm{current}}^{U}
=\max_a\sum_sP(s)\,U(a,s),
\]

và EVPI/EVSI phải tính lại **trên cùng thang utility**. Không được trộn một EVSI theo utility với **phí tiền VND** mà không quy đổi/chấp nhận được.

### 14.2. Ràng buộc có thể quan trọng hơn một phép tối ưu đơn lẻ

Nếu pháp lý không cho phép chạy thử trên một nhóm người, không chọn test chỉ vì EVSI dương. Nếu triển khai gây thiệt hại tối đa vượt một ngưỡng rủi ro đã phê duyệt, chính sách Launch có thể bị loại ngay từ tập hành động. **VOI trong tập hành động được phép** khác VOI của bảng hai hành động tự do.

### 14.3. Decision impact và uncertainty có thể cùng thay đổi

Một phép dự báo mới có thể giảm phương sai dự báo nhưng **không** dịch posterior qua ngưỡng ra quyết định; EVSI≈0. Ngược lại, tín hiệu ít chính xác theo một metric tổng hợp nhưng **giúp phân biệt đúng những trường hợp gần ngưỡng payoff lớn** có thể có EVSI đáng kể. Vì thế nên ưu tiên **decision-focused evaluation**.

## 15. Từ “muốn thêm dữ liệu” sang “thiết kế thu thập nào?”

Một đề xuất nghiên cứu cần nêu tối thiểu:

| Trường thiết kế | Câu hỏi cần trả lời |
|---|---|
| **Decision owner** | Ai có quyền Launch/Keep và deadline nào? |
| **States/unknowns** | Chưa biết nhu cầu, chi phí, rủi ro kỹ thuật, adoption hay causal lift? |
| **Action set** | Launch/Keep/Pilot/Delay/Rollback có khả thi thật không? |
| **Baseline** | Nếu không thu thập, sẽ quyết gì và EV/risk ra sao? |
| **Observation** | Khảo sát, diary study, A/B, logs, audit, dự báo hay market research sẽ trả tín hiệu gì? |
| **Likelihood** | Phân phối kết quả quan sát khi từng state xảy ra; bằng chứng từ đâu? |
| **Update rule** | Làm sao tính posterior hoặc interval sau mỗi tín hiệu? |
| **Policy mapping** | Tín hiệu nào làm đổi hành động? Ngưỡng và tie-break? |
| **Data contract** | Sampling frame, eligibility, grain, timezone, missingness, instrumentation? |
| **Risks/bias** | Nonresponse, selection, leakage, confounding, privacy, data drift? |
| **Decision costs** | Phí, thời gian, mất cơ hội, tổn thất do thử nghiệm, rollback? |
| **Stopping rule** | Khi nào dừng thu thập và chốt quyết định? |
| **Value metric** | EVSI, net value, regret, decision error rate, guardrails? |
| **Post-decision review** | Kiểm thực tế, học lại prior/likelihood và phiên bản báo cáo thế nào? |

### 15.1. Tăng cỡ mẫu không đồng nghĩa tăng VOI đơn điệu theo lợi ích ròng

Nếu một mẫu lớn hơn thật sự cho thông tin tốt hơn theo nghĩa có thể mô phỏng mẫu nhỏ từ mẫu lớn **miễn phí**, **EVSI thô** lý thuyết không giảm khi có thể bỏ qua bớt dữ liệu. Nhưng **chi phí tăng theo `n`**, thời gian thu thập dài hơn và mẫu bổ sung có thể ít đại diện hơn; **net value** có thể đạt cực đại ở một cỡ mẫu trung bình.

Không tối ưu cỡ mẫu chỉ để `p\text{-value}<0.05`; phải xét **sự khác biệt kỳ vọng trong quyết định** do kết quả nghiên cứu gây ra. Trong thí nghiệm A/B thực, cỡ mẫu còn chịu các yêu cầu kiểm định, quyền khách và vận hành.

### 15.2. Thu thập thông tin không phải luôn là làm A/B

- **Dữ liệu log đúng grain** có thể giải quyết bất định về đo lường.
- **Phỏng vấn định tính** có thể mở rộng tập hành động hoặc phát hiện rủi ro chưa mô hình.
- **Pilot kỹ thuật** có thể xác định chi phí/khả năng triển khai.
- **A/B ngẫu nhiên hóa** hữu ích khi chưa biết tác động nhân quả của can thiệp, nếu thiết kế được và có đủ điều kiện.
- **Đối soát ledger** có thể phát hiện sai KPI mà không cần test tác động.
- **Nguồn bên ngoài** có thể dự báo nhu cầu, nhưng phải kiểm độ lệch phân phối với population mục tiêu.

Chọn phương pháp theo **loại không chắc chắn** cần giảm, không theo công cụ đã có sẵn trong nhóm.

## 16. Phân biệt predictive information và causal information

**Dự báo tốt** không tự trả lời “điều gì xảy ra nếu Launch?” Tình huống minh họa H/L giả định payoff của Launch trong từng trạng thái đã biết. Nếu các payoff **chưa biết**, chỉ dự báo “ai có khả năng booking” vẫn không xác định được **incremental effect** của thay đổi sản phẩm.

### 16.1. Hai câu hỏi khác nhau

- **Predictive:** “Trong các tuần tới, booking sẽ ở mức nào?” Có thể cần time series, regression, calibration, tracking.
- **Causal:** “Nếu triển khai bước đặt thuê mới thay vì Keep, booking/lợi nhuận sẽ đổi bao nhiêu?” Có thể cần randomized experiment hoặc phương pháp causal inference với giả định rõ.

**EVSI chỉ đúng khi mô hình nối tín hiệu vào các payoff theo hành động đã được đặc tả hợp lý**. Nếu lấy propensity-to-convert score rồi dùng như treatment effect, quyết định có thể sai dù score dự đoán rất chuẩn.

### 16.2. Bẫy selection và post-treatment information

Ví dụ một khảo sát chỉ hỏi những người **đã hoàn thành booking** sẽ loại bỏ người gặp lỗi trước đó; estimate có thể lạc quan. Một chỉ số chỉ đo được **sau Launch** không thể được dùng như tín hiệu “biết trước Launch” trừ khi test/pilot là **một hành động học hỏi riêng** có chi phí và ảnh hưởng thực tế được tính.

**Một pilot có thể tự tạo payoff và rủi ro ngay trong quá trình học.** Khi đó mở rộng cây quyết định thành **Pilot → Observe → Launch/Keep**, với chi phí và outcome pilot, thay vì gộp Pilot vào một “test miễn phí” không có tác động.

## 17. Ví dụ nâng cao độc lập: Beta–Binomial cho giá trị một khảo sát nhỏ

**Ca riêng, không gộp tiền hay dữ liệu với bài toán Launch/Keep:** Một nhóm giả định cân nhắc **gửi thông báo nhắc lịch** cho một chiến dịch. Tỷ lệ phản hồi chưa biết là `p`; trước khảo sát, giả sử:

\[
p\sim\operatorname{Beta}(2,2),\qquad E[p]=2/(2+2)=0.5.
\]

Hai hành động:
- **Send:** expected payoff **`1000p-400` nghìn VND** (trong một chiến dịch, theo giả định công thức này).
- **Do not send:** payoff 0 nghìn VND.

**Chưa quan sát thêm:** Expected payoff của Send:

\[
E[1000p-400]=1000(0.5)-400=\boxed{100\text{ nghìn VND}},
\]

nên chọn **Send**, `V_{\mathrm{current}}=100` (nghìn VND).

### 17.1. Thu thập hai quan sát Bernoulli

Giả sử có thể lấy **hai phản hồi độc lập có điều kiện trên `p`**:

\[
X\mid p\sim\operatorname{Binomial}(2,p).
\]

Với prior Beta(2,2), posterior sau quan sát `X=x` là:

\[
p\mid X=x\sim\operatorname{Beta}(2+x,2+2-x)
=\operatorname{Beta}(2+x,4-x).
\]

Posterior mean:

\[
E[p\mid X=x]=\frac{2+x}{6}.
\]

**Prior predictive** của `X` là Beta–Binomial, cụ thể:
- `P(X=0)=0.30`;
- `P(X=1)=0.40`;
- `P(X=2)=0.30`.

Một cách kiểm: `P(X=2)=E[p^2]=2(3)/(4(5))=6/20=0.30`; do prior đối xứng, `P(X=0)=0.30`; còn lại `0.40`.

| Kết quả khảo sát `X` | Xác suất trước khảo sát | Posterior mean `E[p\mid X]` | EV Send (nghìn VND) | Chính sách |
|---|---:|---:|---:|---|
| **0/2** | **0,30** | **2/6≈0,3333** | **≈−66,67** | **Do not send** |
| **1/2** | **0,40** | **3/6=0,5** | **100** | **Send** |
| **2/2** | **0,30** | **4/6≈0,6667** | **≈266,67** | **Send** |

Giá trị chính sách với thông tin hai quan sát, **trước chi phí lấy mẫu**:

\[
\begin{aligned}
V_{\mathrm{sample}}
&=0.30(0)+0.40(100)+0.30(266.666\ldots)\\
&=0+40+80=\boxed{120\text{ nghìn VND}}.
\end{aligned}
\]

Do đó:

\[
\boxed{EVSI=120-100=20\text{ nghìn VND}}.
\]

Nếu toàn bộ chi phí thu thập hai phản hồi và thời gian xử lý là **15 nghìn VND**, net incremental value `20-15=\boxed{5}` nghìn VND. Nếu chi phí **25 nghìn**, net incremental value `20-25=-5` nghìn VND: không thu thập theo quy tắc hiện tại.

### 17.2. EVPI của ca Beta–Binomial là bao nhiêu?

Với `p\sim Beta(2,2)`, mật độ `f(p)=6p(1-p)`. Nếu biết chính xác `p`, Send khi `1000p-400>0` tức `p>0.40`.

\[
\begin{aligned}
V_{\mathrm{perfect}}
&=E[\max(1000p-400,0)]\\
&=\int_{0.4}^{1}(1000p-400)\,6p(1-p)\,dp\\
&=\boxed{151.2\text{ nghìn VND}}.
\end{aligned}
\]

Chi tiết để kiểm: `P(p>0.4)=1-[3(0.4)^2-2(0.4)^3]=0.648` và `E[p\mathbf1_{p>0.4}]=0.4104`. Vì vậy `1000(0.4104)-400(0.648)=410.4-259.2=151.2`.

\[
\boxed{EVPI=151.2-100=51.2\text{ nghìn VND}}.
\]

Như mong đợi: `0\le EVSI(2\text{ quan sát})=20\le EVPI=51.2`, **cùng một utility, prior và cửa sổ**, nhưng **đơn vị** ở ví dụ này là **nghìn VND**, không phải triệu VND như ca chính.

### 17.3. Không được áp công thức Beta một cách mù quáng

- Hai phản hồi được lấy **có điều kiện độc lập** trên cùng `p` và đại diện cho population cần ra quyết định.
- Công thức payoff tuyến tính `1000p-400` giả định đúng; nếu phản hồi “yes” trong khảo sát không phải hành vi thật, tính toán mất hiệu lực.
- Nếu dữ liệu khảo sát có nonresponse, cùng khách, seasonality hoặc lựa chọn mẫu, Beta–Binomial đơn giản chưa phù hợp.
- Nếu pilot tác động vào khách thật hoặc có tổn thất trong quá trình thu thập, nó phải được cộng vào **cost/payoff** của nhánh sample.
- **Đừng cộng EVSI 20 nghìn VND** với **EVSI 7,2 triệu VND** của ca Launch/Keep: đây là **hai quyết định không liên quan**.

## 18. Python/NumPy: tính EVPI và EVSI bằng ma trận

Bộ ví dụ chính có **2 hành động, 2 trạng thái, 2 tín hiệu**. Chúng ta tính chính xác bằng `numpy`, không cần mô phỏng.

**Hợp đồng các trục:**
- `prior`: thứ tự `[H,L]`;
- `payoff`: hàng `[launch,keep]` × cột `[H,L]`, đơn vị **triệu VND**;
- `likelihood`: hàng `[H,L]` × cột `[positive,negative]`, tức `P(T=t\mid S=s)`.

```python
import numpy as np

states = np.array(["H", "L"])
actions = np.array(["launch", "keep"])
signals = np.array(["positive", "negative"])

prior = np.array([0.40, 0.60])
payoff = np.array([
    [120.0, -40.0],  # launch if H/L
    [0.0, 0.0],      # keep if H/L
])
likelihood = np.array([
    [0.80, 0.20],    # P(+|H), P(-|H)
    [0.30, 0.70],    # P(+|L), P(-|L)
])
assert payoff.shape == likelihood.shape == (2, 2)
assert np.isclose(prior.sum(), 1)
assert np.allclose(likelihood.sum(axis=1), 1)

prior_payoffs = payoff @ prior
current_value = float(prior_payoffs.max())
current_action = actions[prior_payoffs.argmax()]

perfect_value = float(
    np.dot(prior, payoff.max(axis=0))
)
evpi = perfect_value - current_value

joint = prior[:, None] * likelihood
signal_probabilities = joint.sum(axis=0)
posterior = joint / signal_probabilities[None, :]
conditional_payoffs = payoff @ posterior

best_indices = conditional_payoffs.argmax(axis=0)
best_conditional_values = conditional_payoffs.max(axis=0)
sample_value = float(
    np.dot(signal_probabilities, best_conditional_values)
)
evsi = sample_value - current_value
test_cost = 5.0
net_incremental = evsi - test_cost

assert np.allclose(joint, [[0.32, 0.08], [0.18, 0.42]])
assert np.allclose(signal_probabilities, [0.5, 0.5])
assert np.allclose(posterior, [[0.64, 0.16], [0.36, 0.84]])
assert np.allclose(prior_payoffs, [24, 0])
assert np.allclose(conditional_payoffs, [[62.4, -14.4], [0, 0]])
assert np.isclose(current_value, 24)
assert np.isclose(perfect_value, 48)
assert np.isclose(evpi, 24)
assert np.isclose(sample_value, 31.2)
assert np.isclose(evsi, 7.2)
assert np.isclose(net_incremental, 2.2)
assert 0 <= evsi <= evpi

print({
    "before_action": current_action,
    "current_value_mVND": current_value,
    "best_action_after_signal": dict(
        zip(signals, actions[best_indices])
    ),
    "posterior": posterior,
    "perfect_value_mVND": perfect_value,
    "sample_value_mVND": sample_value,
    "EVPI_mVND": evpi,
    "EVSI_mVND": evsi,
    "net_incremental_mVND": net_incremental,
})
```

**Lỗi phổ biến:** `joint=prior[:,None]*likelihood` chưa là posterior; phải chia **theo từng cột tín hiệu** để tổng trạng thái bằng 1. Nếu dùng sai thứ tự H/L, ma trận vẫn đúng shape nhưng kết quả sai. Khi xây công cụ nội bộ, dùng named axes hoặc `pandas` index/columns để kiểm.

## 19. Python: dùng mô phỏng Monte Carlo để kiểm chéo

Với ma trận nhỏ, có thể tính EVSI chính xác ở mục 18. **Monte Carlo** hữu ích khi nhiều trạng thái/tín hiệu và có chính sách phức tạp, nhưng kết quả hữu hạn **chỉ xấp xỉ** giá trị kỳ vọng.

```python
import numpy as np

R = 200_000
rng = np.random.default_rng(20261215)

# Một replicate = một kỳ ra quyết định, KHÔNG phải một user.
is_high = rng.random(R) < 0.40
p_positive = np.where(is_high, 0.80, 0.30)
test_positive = rng.random(R) < p_positive

launch_payoff = np.where(is_high, 120.0, -40.0)
value_without_test = launch_payoff
value_with_test = np.where(test_positive, launch_payoff, 0.0)

# Paired difference trên cùng state và signal.
gain = value_with_test - value_without_test
evsi_mc = gain.mean()
mcse_gain = gain.std(ddof=1) / np.sqrt(R)

print("Monte Carlo baseline EV:", value_without_test.mean())
print("Monte Carlo test-policy EV:", value_with_test.mean())
print("Monte Carlo EVSI:", evsi_mc)
print("Paired Monte Carlo SE:", mcse_gain)
print("Analytical EVSI:", 7.2)
print("Monte Carlo net incremental after 5m fee:", evsi_mc - 5.0)

assert is_high.shape == (R,)
assert test_positive.shape == (R,)
assert np.all(np.isin(launch_payoff, [-40.0, 120.0]))
```

**Không tự viết một giá trị cụ thể cho `evsi_mc` trước khi chạy.** Mô phỏng nhiều lần dao động quanh 7,2 triệu VND. Lấy hiệu **có ghép cặp trên cùng trạng thái** giúp giảm nhiễu Monte Carlo so với hai lần mô phỏng độc lập.

### 19.1. Ba loại sai số phải tách

1. **Model/parameter uncertainty:** prior 0,4, likelihood 0,8/0,3 và payoff có thể được ước lượng sai hoặc không áp dụng được ngoài môi trường kiểm chứng.
2. **Sampling uncertainty:** kết quả khảo sát/thí nghiệm thực do mẫu hữu hạn, nonresponse và chọn mẫu.
3. **Monte Carlo error:** giá trị từ `R` draws dao động quanh kỳ vọng **theo mô hình đã giả định**; tăng R giảm MC error, **không** sửa model bias.

**MCSE nhỏ** không chứng minh EVSI thật đã được ước lượng chính xác nếu payoff chưa kiểm chứng. Có thể dùng nhiều seed hoặc diagnostic convergence, nhưng quan trọng hơn là **sensitivity với prior/likelihood/payoff**.

## 20. Python: sensitivity grid và tín hiệu không thể xảy ra

Một cách ổn định để tính `V_{\mathrm{sample}}` mà **không chia cho `P(T)`**:

\[
V_{\mathrm{sample}}
=\sum_t\max_a\sum_sP(s,t)\,U(a,s).
\]

Công thức dùng **joint-weighted payoff** nên còn hợp lệ khi một loại tín hiệu có xác suất bằng 0 (không cần tính posterior `0/0`).

```python
import numpy as np

def binary_test_voi(p_high, sensitivity, false_positive_rate):
    if not (0 <= p_high <= 1):
        raise ValueError("p_high must be between 0 and 1")
    if not (0 <= sensitivity <= 1):
        raise ValueError("sensitivity must be between 0 and 1")
    if not (0 <= false_positive_rate <= 1):
        raise ValueError("false_positive_rate must be between 0 and 1")

    prior = np.array([p_high, 1-p_high])
    payoff = np.array([[120.0, -40.0], [0.0, 0.0]])
    likelihood = np.array([
        [sensitivity, 1-sensitivity],
        [false_positive_rate, 1-false_positive_rate],
    ])
    joint = prior[:, None] * likelihood

    current = float((payoff @ prior).max())
    perfect = float(np.dot(prior, payoff.max(axis=0)))
    sample = float((payoff @ joint).max(axis=0).sum())

    evsi = sample - current
    evpi = perfect - current
    assert -1e-10 <= evsi <= evpi + 1e-10
    return {
        "current": current,
        "sample": sample,
        "EVSI": evsi,
        "EVPI": evpi
    }

base = binary_test_voi(0.4, 0.8, 0.3)
weak = binary_test_voi(0.4, 0.6, 0.3)
strong = binary_test_voi(0.4, 0.9, 0.1)
low_prior = binary_test_voi(0.2, 0.8, 0.3)
high_prior = binary_test_voi(0.8, 0.8, 0.3)
uninformative = binary_test_voi(0.4, 0.5, 0.5)

assert np.isclose(base["EVSI"], 7.2)
assert np.isclose(base["EVPI"], 24)
assert np.isclose(weak["EVSI"], 0)
assert np.isclose(strong["EVSI"], 16.8)
assert np.isclose(low_prior["EVSI"], 9.6)
assert np.isclose(high_prior["EVSI"], 0)
assert np.isclose(uninformative["EVSI"], 0)

for name, row in [
    ("base", base), ("weak", weak),
    ("strong", strong), ("prior_0.2", low_prior),
    ("prior_0.8", high_prior), ("uninformative", uninformative)
]:
    print(name, row)
```

**Không gọi overall accuracy của test là likelihood:** Cần ít nhất `P(+\mid H)` và `P(+\mid L)` (hoặc đủ tham số của mô hình tín hiệu) để tính hậu nghiệm. Accuracy chung phụ thuộc prevalence của H/L và có thể che khả năng phân biệt gần ngưỡng quyết định.

### 20.1. Test mạnh có thể vẫn không đáng mua

Test mạnh `sensitivity=0,90`, `false-positive=0,10` có `EVSI=16,8`. Nếu tổng phí và mất cơ hội = **18 triệu VND**, net gain `16,8-18=-1,2` → **không test**. Test yếu `EVSI=0` mà phí 1 triệu → net gain **−1**. **Không mua nghiên cứu chỉ vì accuracy cao.**

## 21. Python: tính Beta–Binomial bằng SciPy (ca độc lập)

Phần này **độc lập** với quyết định Launch/Keep. Đơn vị payoff là **nghìn VND**. `scipy.stats.betabinom` cho phân phối predictive của `X`; `scipy.integrate.quad` giúp kiểm EVPI tính tay.

```python
import numpy as np
from scipy.stats import betabinom
from scipy.integrate import quad

alpha, beta_prior = 2, 2
n_responses = 2
x = np.arange(n_responses + 1)

px = betabinom.pmf(
    x, n=n_responses, a=alpha, b=beta_prior
)
posterior_mean = (
    (alpha + x) / (alpha + beta_prior + n_responses)
)
send_ev = 1000 * posterior_mean - 400
best_given_x = np.maximum(send_ev, 0.0)

current = max(1000*alpha/(alpha+beta_prior)-400, 0.0)
sample = float(np.dot(px, best_given_x))
evsi = sample - current

perfect, integration_error_estimate = quad(
    lambda p: max(1000*p-400, 0) * 6*p*(1-p),
    0, 1
)
evpi = perfect - current

assert np.allclose(px, [0.30, 0.40, 0.30])
assert np.allclose(posterior_mean, [2/6, 3/6, 4/6])
assert np.isclose(current, 100.0)
assert np.isclose(sample, 120.0)
assert np.isclose(evsi, 20.0)
assert np.isclose(perfect, 151.2)
assert np.isclose(evpi, 51.2)
assert evsi <= evpi

print({
    "X_predictive_probabilities": px.tolist(),
    "posterior_p_mean": posterior_mean.tolist(),
    "current_thousand_VND": current,
    "sample_thousand_VND": sample,
    "EVSI_thousand_VND": evsi,
    "EVPI_thousand_VND": evpi,
    "quadrature_error_estimate": integration_error_estimate,
})
```

**Không tự gán đây là số đã chạy trong sản phẩm.** Các số `0.30/0.40/0.30` và `100/120/151.2` là kết quả **đại số/tích phân từ mô hình giả định**, không phải quan sát khách hàng. `SciPy` là thư viện dùng khi thực hành; worker **không cài hoặc chạy** gói tại bước biên soạn.

## 22. Base R: giải bảng payoff và posterior

Base R đủ tính ma trận Bayes; không cần package. Thứ tự hàng/cột là một phần của hợp đồng dữ liệu.

```r
prior <- c(H=0.40,L=0.60)
payoff <- rbind(
  launch=c(H=120,L=-40),
  keep=c(H=0,L=0)
)
likelihood <- matrix(
  c(0.80,0.20,0.30,0.70),
  nrow=2, byrow=TRUE,
  dimnames=list(
    c("H","L"),
    c("positive","negative")
  )
)

stopifnot(
  isTRUE(all.equal(sum(prior),1)),
  all(abs(rowSums(likelihood)-1)<1e-12)
)
prior_ev <- as.vector(payoff %*% prior)
names(prior_ev) <- rownames(payoff)
current <- max(prior_ev)
perfect <- sum(prior * apply(payoff,2,max))
EVPI <- perfect-current

joint <- sweep(likelihood,1,prior,"*")
p_signal <- colSums(joint)
posterior <- sweep(joint,2,p_signal,"/")
conditional_ev <- payoff %*% posterior

best_conditional_ev <- apply(conditional_ev,2,max)
best_idx <- apply(conditional_ev,2,which.max)
policy <- rownames(payoff)[best_idx]
sample_value <- sum(p_signal*best_conditional_ev)
EVSI <- sample_value-current
net_gain <- EVSI-5

stopifnot(
  isTRUE(all.equal(current,24)),
  isTRUE(all.equal(perfect,48)),
  isTRUE(all.equal(EVPI,24)),
  isTRUE(all.equal(sample_value,31.2)),
  isTRUE(all.equal(EVSI,7.2)),
  isTRUE(all.equal(net_gain,2.2)),
  isTRUE(all.equal(unname(p_signal),c(0.5,0.5))),
  isTRUE(all.equal(unname(posterior[1,]),c(0.64,0.16)))
)
print(list(
  current=current, perfect=perfect,
  posterior=posterior, policy=policy,
  EVPI=EVPI, EVSI=EVSI, net_gain=net_gain
))
```

**Đọc đúng:** `sweep(likelihood,1,prior,"*")` nhân theo **hàng trạng thái**; `sweep(joint,2,p_signal,"/")` chia theo **cột tín hiệu**. Nếu nhầm chiều, ma trận vẫn là 2×2 nhưng posterior sai. Sử dụng `stopifnot` và so với bảng xác suất chung ở mục 5 để kiểm.

## 23. SQL: lưu quyết định thành bảng kiểm toán được

SQL minh họa dưới là **PostgreSQL-style, dùng CTE VALUES với dữ liệu giả định**, không trỏ đến bảng của doanh nghiệp. Thay vì tính posterior từng tín hiệu rồi nhân `P(t)`, ta dùng trực tiếp `P(s,t)U(a,s)` để có:

\[
V_{\mathrm{sample}}=\sum_t\max_a\sum_sP(s,t)U(a,s).
\]

```sql
WITH
states(state, p_state) AS (
  VALUES
    ('H', 0.40::numeric),
    ('L', 0.60::numeric)
),
payoffs(action, state, payoff_m_vnd) AS (
  VALUES
    ('launch','H',120.0::numeric),
    ('launch','L',-40.0::numeric),
    ('keep','H',0.0::numeric),
    ('keep','L',0.0::numeric)
),
likelihoods(state, signal, p_signal_given_state) AS (
  VALUES
    ('H','positive',0.80::numeric),
    ('H','negative',0.20::numeric),
    ('L','positive',0.30::numeric),
    ('L','negative',0.70::numeric)
),
current_per_action AS (
  SELECT p.action,
         SUM(s.p_state*p.payoff_m_vnd) AS expected_value
  FROM states AS s
  JOIN payoffs AS p ON p.state=s.state
  GROUP BY p.action
),
current_value AS (
  SELECT MAX(expected_value) AS v
  FROM current_per_action
),
perfect_per_state AS (
  SELECT s.state,s.p_state,
         MAX(p.payoff_m_vnd) AS best
  FROM states AS s
  JOIN payoffs AS p ON p.state=s.state
  GROUP BY s.state,s.p_state
),
perfect_value AS (
  SELECT SUM(p_state*best) AS v
  FROM perfect_per_state
),
joint AS (
  SELECT s.state,l.signal,
         s.p_state*l.p_signal_given_state AS p_joint
  FROM states AS s
  JOIN likelihoods AS l ON l.state=s.state
),
value_per_signal_action AS (
  SELECT j.signal,p.action,
         SUM(j.p_joint*p.payoff_m_vnd) AS joint_weighted_value
  FROM joint AS j
  JOIN payoffs AS p ON p.state=j.state
  GROUP BY j.signal,p.action
),
ranked_actions AS (
  SELECT
    signal,action,joint_weighted_value,
    ROW_NUMBER() OVER (
      PARTITION BY signal
      ORDER BY joint_weighted_value DESC, action
    ) AS rn
  FROM value_per_signal_action
),
sample_value AS (
  SELECT SUM(joint_weighted_value) AS v
  FROM ranked_actions
  WHERE rn=1
)
SELECT
  c.v AS current_m_vnd,
  p.v AS perfect_m_vnd,
  si.v AS sample_m_vnd,
  p.v-c.v AS EVPI_m_vnd,
  si.v-c.v AS EVSI_m_vnd,
  si.v-c.v-5.0 AS net_gain_m_vnd
FROM current_value AS c
CROSS JOIN perfect_value AS p
CROSS JOIN sample_value AS si;
```

**Kết quả kỳ vọng từ bảng**, chưa phải kết quả chạy SQL: `current=24`, `perfect=48`, `sample=31.2`, `EVPI=24`, `EVSI=7.2`, `net=2.2` triệu VND.

**Thứ tự tính đúng:** (1) Tính `P(s,t)`, (2) gom `\sum_sP(s,t)U(a,s)` theo **từng cặp (t,a)**, (3) chọn hành động lớn nhất **cho từng tín hiệu** rồi (4) cộng qua các tín hiệu. Chọn action theo state ẩn H/L trước test là **trộm thông tin hoàn hảo**, còn chọn một action chung trước mọi tín hiệu là **bỏ phí test**.

### 23.1. QA một bảng quyết định trong hệ thống thật

- `states` đủ trạng thái, không trùng và tổng prior bằng 1?
- `likelihoods` đủ các tổ hợp `(state,signal)`, đúng phiên bản và mỗi hàng sum = 1?
- `payoffs` có đúng một payoff cho mỗi `(action,state)`, không join fanout?
- Hợp đồng tiền **triệu VND/kỳ** nhất quán, không trộn doanh thu với margin hoặc chi phí test?
- `signal` biết **trước deadline** và trên population tương đương, không chứa dữ liệu sau outcome?
- `NULL` do thiếu dữ liệu không bị diễn giải là payoff 0 hoặc probability 0?
- Test cost được trừ **một lần** nếu phí cố định, không nhân lại theo số state?
- Đã version hóa `prior`, likelihood, payoff, owner và thời điểm phê duyệt?

## 24. Kiểm chứng tín hiệu trước khi trả tiền thu thập dữ liệu

EVSI được tính từ **likelihood** giả định. Trong sản phẩm thật, `P(+\mid H)` và `P(+\mid L)` không tự xuất hiện; cần thiết kế quy trình ước lượng, kiểm độ tin cậy và tính chuyển giao được.

### 24.1. Một bảng kiểm định giả định, **không** phải log production

Để minh họa cách **ước lượng** hai khả năng test, giả sử một bộ đánh giá *độc lập* gồm 100 trường hợp đã được xác nhận H và 100 trường hợp xác nhận L:

| Trạng thái chuẩn tham chiếu | Test positive | Test negative | Tổng |
|---|---:|---:|---:|
| **H** | **80** | **20** | **100** |
| **L** | **30** | **70** | **100** |

Khi đó:

\[
\widehat{P}(+\mid H)=80/100=\boxed{0.80},
\qquad
\widehat{P}(+\mid L)=30/100=\boxed{0.30}.
\]

Đây chỉ là **minh họa** cách kiểm test, không phải bằng chứng 0,80/0,30 đúng trên mọi population.

**Bẫy quan trọng:** Bộ kiểm định có **100 H/100 L được chọn có chủ đích**, tức tỉ lệ H trong mẫu đánh giá = 50%, **không chứng minh prior của kỳ quyết định là 50%**. Phải ước lượng prior từ population/horizon cần quyết định (ở ca chính giả định `P(H)=0.40`). Lẫn tỉ lệ theo *sampling frame* với prior thực làm sai hậu nghiệm và EVSI.

### 24.2. Sự bất định của các ước lượng likelihood

Với 100 ca H và 100 ca L, ước lượng sensitivity/FPR vẫn có **sampling error**. Ví dụ chỉ bằng phương sai nhị thức gần đúng:

\[
SE(\widehat{s})\approx
\sqrt{\frac{0.8(0.2)}{100}}
=\boxed{0.04},
\]

\[
SE(\widehat{f})\approx
\sqrt{\frac{0.3(0.7)}{100}}
\approx\boxed{0.0458}.
\]

Những SE này chỉ có nghĩa nếu dữ liệu **độc lập phù hợp, ground-truth state đáng tin**; với lựa chọn mẫu theo cụm hoặc label sai, không được dùng chúng như bảo đảm chắc chắn.

Cần báo khoảng bất định của `s,f` và chạy sensitivity/expected value over posterior parameters hoặc kịch bản bất lợi. Nếu **EVSI=7,2** và phí **5**, chênh chỉ **+2,2 triệu VND**; một thay đổi hợp lý của likelihood/chi phí có thể đảo quyết định.

### 24.3. Gold standard khó hơn khi H/L là trạng thái tiềm ẩn

Nếu H/L chỉ có thể xác định sau khi Launch, dữ liệu calibration gồm toàn bộ nhóm **đã được launch** có thể chịu **selection bias**. Đừng giả định trạng thái H/L của các kỳ Keep đã được quan sát đầy đủ. Cần:
- thiết kế kiểm chứng đồng nhất theo trạng thái và thời gian;
- nếu cần, nghiên cứu ngẫu nhiên hóa/đối chứng thích hợp;
- kiểm thiếu nhãn, ngưỡng xác định H/L, outcome maturity, data leakage;
- đo drift theo mùa vụ, kênh, phân khúc, quy trình tracking.

Khi không có ground truth đủ mạnh, nên mô tả likelihood như **tham số từ giả định chuyên gia**, chạy kịch bản rộng và cân nhắc **giá trị của việc kiểm chứng chất lượng test trước**, thay vì gán 0,80/0,30 như số đã xác nhận.

## 25. Sensitivity của **net value**: quyết định có bền không?

Giữ prior `0,40` và payoff `+120/-40` của ca chính, xét ba test giả định khác nhau. Tổng phí thu thập và vận hành **5 triệu VND**, không có delay:

| Chất lượng tín hiệu | `P(+\mid H)` | `P(+\mid L)` | EVSI trước phí | Net incremental EVSI − 5 |
|---|---:|---:|---:|---:|
| **Yếu** | **0,60** | **0,30** | **0** | **−5,0** |
| **Gốc** | **0,80** | **0,30** | **7,2** | **+2,2** |
| **Tốt hơn** | **0,90** | **0,10** | **16,8** | **+11,8** |

**Các hàng là những test thay thế, không cộng lại.** Nếu độ tin cậy test gốc chưa được chứng minh và chi phí không chắc, kết luận “test đáng mua” chỉ nên ghi là **có điều kiện**.

### 25.1. Khi nào ngừng thu thập?

Ngừng thu thập và chốt hành động khi:
- deadline quyết định đã đến;
- chi phí biên/delay của một vòng nghiên cứu mới lớn hơn **expected incremental value of thêm thông tin** trong trạng thái hiện tại;
- mọi kết quả khả dĩ không còn làm đổi hành động;
- đã đạt tiêu chí **an toàn, pháp lý, vận hành**, hoặc không đủ quyền tiếp tục;
- không thể giảm nguồn bất định chi phối bằng phương pháp đang thu thập.

**Không dùng quy tắc “dừng khi p-value < 0,05”** tùy tiện: nếu đang chạy thí nghiệm thống kê, optional stopping cần thiết kế kiểm định tuần tự hợp lệ. Quy tắc dừng theo VOI phải được định nghĩa trên **chính sách, hậu nghiệm, tác động lên payoff và chi phí**; không biến thí nghiệm thành việc xem dữ liệu đến khi có kết quả mong muốn.

### 25.2. Giá trị của thông tin còn phụ thuộc khả năng hành động

Giả sử test positive xuất hiện, nhưng chức năng **không thể Launch vì deadline đã qua**. Khi đó output có thể giúp học cho quý sau nhưng **không tạo EVSI cho quyết định hiện tại** đã đóng. Nếu muốn tính lợi ích tái sử dụng ở quý sau, phải định nghĩa **một quyết định tương lai khác**, payoff, discount và quyền sử dụng dữ liệu; không cộng lợi ích tương lai một cách không rõ ràng vào EVSI của kỳ gốc.

### 25.3. Bài toán một lần khác quyết định lặp lại

EVSI **7,2 triệu VND** ở ca chính là trên **một kỳ quyết định được đặc tả**. Nếu quyết định lặp lại 12 kỳ:
- không nhân tự động `7.2×12`: một test đầu năm có thể hữu ích suốt năm, nhưng trạng thái, payoff, prior, tín hiệu và cách học lại thay đổi theo thời gian;
- cần mô hình chính sách nhiều kỳ (*dynamic programming*, *Bayesian sequential decision-making*) nếu thông tin có giá trị tái sử dụng và quyết định trước ảnh hưởng trạng thái sau;
- khi dữ liệu mới làm đổi mô hình, phải update beliefs mà không tính cùng giá trị thông tin hai lần.

## 26. Mẫu báo cáo đề xuất cho người ra quyết định

**Tiêu đề đề xuất:** “Có nên chi 5 triệu VND để kiểm tra nhu cầu trước khi Launch?”

| Trường | Giá trị trong **tình huống tổng hợp** |
|---|---|
| **Decision owner** | Người có quyền Launch/Keep trong kỳ giả định |
| **Không test** | Launch ngay; expected payoff **+24 triệu VND** |
| **States** | `H/L`, prior **0,40/0,60** |
| **Payoff Launch** | `+120` nếu H, `−40` nếu L; Keep `0` |
| **Test** | Positive/negative; likelihood `0.80/0.20` khi H, `0.30/0.70` khi L |
| **Policy sau test** | Positive → Launch, negative → Keep |
| **EV với thông tin hoàn hảo** | **48 triệu VND** |
| **EVPI** | **24 triệu VND** |
| **EV có test trước phí** | **31,2 triệu VND** |
| **EVSI** | **7,2 triệu VND** |
| **Phí test** | **5 triệu VND**, không có trễ |
| **Expected incremental net benefit** | **+2,2 triệu VND** |
| **Khuyến nghị có điều kiện** | **Thực hiện test** nếu likelihood, chi phí, deadline và ràng buộc được xác nhận |
| **Điểm chưa chắc** | Validity của prior/payoff/test, rủi ro mẫu, thời gian chờ, quyền khách hàng |
| **Next step** | Kiểm likelihood bằng nguồn đánh giá độc lập, xác nhận budget và decision cutoff |

**Mẫu trình bày ngắn cho lãnh đạo:**

> “Trong mô hình giả định của kỳ kế hoạch, không kiểm tra thì hành động tối ưu là Launch ngay, với lợi ích kỳ vọng tăng thêm 24 triệu VND so với Keep. Một phép kiểm nhu cầu có tín hiệu positive/negative được giả định có sensitivity 80% và false-positive rate 30%. Nếu mua test, chính sách đề xuất là Launch khi positive và Keep khi negative; lợi ích kỳ vọng trước phí là 31,2 triệu. EVSI là 7,2 triệu và phí test 5 triệu, tạo giá trị kỳ vọng tăng thêm ròng 2,2 triệu. Kết luận **chỉ đúng khi** test đến trước hạn, không làm thay đổi payoffs, các tham số được kiểm chứng và rủi ro không vượt giới hạn cho phép. Trước khi phê duyệt, cần xác nhận chất lượng test trên population mục tiêu, thời gian và chi phí đầy đủ.”

### 26.1. Báo cáo cả nhánh thua lỗ để người ra quyết định hiểu rủi ro

Chi phí 5 được trả trước và không hoàn lại:
- Nếu **positive**, expected payoff sau chi phí `62.4-5=\boxed{57.4}`.
- Nếu **negative**, chọn Keep và vẫn phải chịu test cost: `0-5=\boxed{-5}`.
- Trung bình theo xác suất `0.5(57.4)+0.5(-5)=28.7-2.5=\boxed{26.2}`.

**Không hứa mỗi lần test đều tạo lợi nhuận.** Ngay cả khi chính sách test có expected net value cao hơn, có thể kết thúc nhánh negative với chi phí nghiên cứu mà không Launch. Bảng này chỉ là **điều kiện theo tín hiệu**; trong mỗi nhánh trạng thái H/L thật vẫn không chắc chắn.

### 26.2. Quyết định phải được ghi lại trước khi có kết quả

Một **decision log** nên có:
- `decision_id`, version và owner;
- `action_set`, payoff scale/horizon, ràng buộc không thương lượng;
- `prior` và evidence nguồn;
- `likelihood`, calibration window, cohort và uncertainty;
- `policy_map` cho từng tín hiệu, ngưỡng, tie-break;
- `EVPI/EVSI/net value` cùng phương pháp;
- `test_budget`, SLA, deadline, guardrails;
- `approval_at`, `data_as_of`, `analysis_version`;
- kết quả thực tế, hành động đã chọn, phương pháp đánh giá sau quyết định.

Không viết lại prior và policy **sau khi đã biết kết quả** để “chứng minh” quyết định cũ là hợp lý. Việc cập nhật beliefs theo dữ liệu mới là bình thường, nhưng cần lưu version/as-of để kiểm toán.

## 27. Checklist nghiệm thu một đánh giá giá trị thông tin

### 27.1. Đề bài và mô hình quyết định

1. **Decision:** Có ít nhất hai hành động khả thi và một chủ sở hữu đã xác định?
2. **Deadline:** Biết thời điểm phải chọn, tín hiệu đến kịp hay không?
3. **States:** Các trạng thái loại trừ nhau, bao phủ đủ rủi ro theo mô hình?
4. **Prior:** Xác suất cộng bằng 1, nguồn và mức bất định ghi rõ?
5. **Payoff:** Đúng contribution margin/utility, đơn vị, kỳ, baseline và chi phí đã gồm?
6. **Risk constraints:** Tổn thất lớn, an toàn, quyền người dùng, ngân sách có ràng buộc độc lập?
7. **Current policy:** Tính `\max_a E[U(a,S)]` **trước thông tin**, không chọn riêng theo state ẩn?
8. **Perfect information:** Tính `E[\max_aU(a,S)]` đúng thứ tự, lấy chênh ra EVPI?

### 27.2. Nguồn dữ liệu và tính cập nhật

9. **Test design:** Test/khảo sát/pilot tạo tín hiệu cụ thể nào, không phải “thêm dữ liệu” mơ hồ?
10. **Likelihood:** Có `P(t\mid s)` phù hợp population, mỗi state tổng = 1?
11. **Sampling:** Có bias do ai được hỏi, nonresponse, nhóm nhỏ hoặc data missing?
12. **Ground truth:** Trạng thái H/L xác nhận được ở cả nhánh Launch và Keep không?
13. **Temporal validity:** Không dùng dữ liệu sau deadline để ra quyết định trước deadline?
14. **Calibration:** Test có được kiểm trên dữ liệu độc lập, phiên bản phù hợp?
15. **Drift:** Thời gian, kênh, tracking và nguồn có khiến likelihood cũ hết hiệu lực?
16. **Privacy:** Quyền thu thập, lưu và truy cập được thỏa; rủi ro cho người dùng được xét?

### 27.3. Bayes, chính sách và giá trị

17. **Joint:** `P(s,t)=P(s)P(t\mid s)`, tổng mọi ô = 1?
18. **Posterior:** Nếu `P(t)>0`, hậu nghiệm chuẩn hóa theo tín hiệu và tổng state = 1?
19. **Zero-probability signal:** Không làm `0/0`, chỉ tính policy ở tín hiệu có thể xảy ra?
20. **Policy:** Tối ưu action **sau mỗi tín hiệu**, không dùng state ẩn?
21. **Threshold:** Có ngưỡng payoff khiến hành động đổi và tie-break?
22. **EVSI:** Giá trị sample chưa phí trừ current; kiểm `0≤EVSI≤EVPI`?
23. **Cost:** Phí, delay, chi phí cơ hội, ảnh hưởng pilot và khả năng tái sử dụng tính đúng một lần?
24. **Net value:** So với phương án không test, không chỉ nói “test tăng accuracy”?
25. **Sensitivity:** Kiểm prior, payoff, likelihood, chi phí có thể đảo quyết định không?

### 27.4. Giao tiếp và vận hành

26. **Uncertainty:** Tách model uncertainty, sampling uncertainty, Monte Carlo error?
27. **Causal identification:** Dự báo tín hiệu không bị lầm thành hiệu ứng nhân quả của Launch?
28. **Commitment:** Đã thống nhất ai ra quyết định sau positive/negative, có thể làm theo?
29. **Documentation:** Có version/as-of, phép tính và log restatement?
30. **Review:** Có kiểm outcome sau quyết định và cải thiện mô hình trong kỳ tiếp theo?

**Câu hỏi cuối trước khi mua thông tin:** “Hãy mô tả **hai kết quả nghiên cứu khác nhau** có thể khiến chúng ta chọn **hai hành động khác nhau**. Nếu không có, EVSI cho quyết định này có thể bằng 0; cần xác nhận lại mục tiêu hoặc lý do phi tiền tệ trước khi tiếp tục.”

## 28. Bài tập thực hành

**Quy ước:** Trừ câu ghi rõ **“kịch bản độc lập”** hoặc **“thay prior/likelihood”**, mọi câu sử dụng **ca Launch/Keep**: prior `P(H)=0.40, P(L)=0.60`, payoff Launch `+120` triệu nếu H, `−40` triệu nếu L, Keep `0`. Test gốc có `P(+\mid H)=0.80`, `P(+\mid L)=0.30`. Mọi giá trị tiền của ca này là **triệu VND trong một kỳ**, trước khi tính phí test nếu không ghi khác.

**Bài 1 — Xác định quyết định.** Ghi rõ hai hành động, hai trạng thái, mốc thời gian và đơn vị payoff trong mô hình chính.

**Bài 2 — Trọng số prior.** Kiểm tra vì sao `P(H)+P(L)=1` và điều gì xảy ra nếu thiếu một trạng thái có khả năng thực tế đáng kể.

**Bài 3 — Không có test.** Tính expected payoff của Launch và Keep, chọn hành động tối ưu khi trung lập rủi ro.

**Bài 4 — Thứ tự của max.** Giải thích sự khác biệt giữa `\max_aE[U(a,S)]` và `E[\max_aU(a,S)]`; phép nào ứng với thông tin hoàn hảo?

**Bài 5 — Biết trạng thái.** Nếu biết H/L trước quyết định, doanh nghiệp sẽ chọn hành động nào ở mỗi trạng thái?

**Bài 6 — EVPI.** Tính giá trị với thông tin hoàn hảo và EVPI. EVPI có phải số tiền chắc chắn nhận được không?

**Bài 7 — Likelihood.** Phân biệt `P(+\mid H)=0.80` với `P(H\mid+)`. Từ hai likelihood gốc tính `P(-\mid H)` và `P(-\mid L)`.

**Bài 8 — Joint H/positive.** Tính `P(H,+)` từ prior và likelihood.

**Bài 9 — Joint L/positive.** Tính `P(L,+)` và kiểm vì sao `P(+)=0.50`.

**Bài 10 — Negative.** Tính `P(H,-)`, `P(L,-)` và `P(-)`.

**Bài 11 — Bayes positive.** Tính posterior `P(H\mid+)` và `P(L\mid+)`.

**Bài 12 — Bayes negative.** Tính `P(H\mid-)` và `P(L\mid-)`. Nói rõ điều kiện nguồn likelihood phải thỏa để posterior có nghĩa.

**Bài 13 — EV nếu positive.** Tính expected payoff Launch sau test positive, chọn action.

**Bài 14 — EV nếu negative.** Tính expected payoff Launch sau test negative, chọn action.

**Bài 15 — Chính sách sau test.** Vì sao không được buộc doanh nghiệp Launch ở cả positive/negative khi mục tiêu là tối đa hóa expected payoff?

**Bài 16 — Sample value.** Tính `V_{\mathrm{sample}}` trước phí test từ hai nhánh tín hiệu.

**Bài 17 — EVSI.** Tính EVSI và kiểm bất đẳng thức với EVPI. Nếu một test miễn phí nhưng không có ý nghĩa, EVSI có thể âm không?

**Bài 18 — Net benefit.** Khi test tốn 5 triệu, tính EV có test sau phí và phần tăng thêm so với Launch ngay.

**Bài 19 — Break-even.** Phí test tối đa nên trả trong mô hình gốc là bao nhiêu? Nếu phí 8 triệu, nên làm gì theo quy tắc trung lập rủi ro?

**Bài 20 — Delay.** Nếu phí 5 triệu và chi phí cơ hội chắc chắn do chờ thêm 4 triệu, giá trị ròng tăng thêm là bao nhiêu? Chú ý tránh tính trùng.

**Bài 21 — Threshold.** Suy ra ngưỡng `q=P(H\mid\cdot)` để Launch tốt hơn Keep. So prior và hai posterior với ngưỡng.

**Bài 22 — Regret.** Tính expected regret không test và sau test. Vì sao `24-16.8` lại liên quan đến EVSI?

**Bài 23 — Tín hiệu yếu (thay likelihood).** Giữ prior `0.40` và payoff gốc nhưng dùng `P(+\mid H)=0.60`, `P(+\mid L)=0.30`. Tính hai posterior và EVSI.

**Bài 24 — Tín hiệu mạnh (thay likelihood).** Với `0.90/0.10`, tính giá trị policy positive → Launch, negative → Keep và EVSI.

**Bài 25 — Prior thay thế.** Giữ test gốc nhưng xét riêng `P(H)=0.20` và `P(H)=0.80`. Tính EVSI mỗi kịch bản; vì sao không cộng hai EVSI này?

**Bài 26 — Đánh giá độ tin cậy.** Một mẫu đánh giá giả định chọn sẵn **100 H/100 L**, trong đó 80 H positive và 30 L positive. Ước lượng sensitivity, false-positive rate và giải thích vì sao không dùng ngay tỉ lệ H của mẫu đánh giá làm prior.

**Bài 27 — Beta–Binomial (kịch bản độc lập).** Với `p\sim Beta(2,2)`, payoff Send `1000p-400` nghìn VND và 2 phản hồi `X\sim Binomial(2,p)`, tính posterior mean `E[p\mid X=x]` với `x=0,1,2`.

**Bài 28 — VOI Beta–Binomial (cùng kịch bản 27).** Dùng `P(X=0,1,2)=(0.30,0.40,0.30)` và `V_{\mathrm{perfect}}=151.2` nghìn VND để tính sample value, EVSI và EVPI. Nếu phí khảo sát 25 nghìn VND thì có nên khảo sát theo EV?

**Bài 29 — Kiểm định mô hình.** Phân biệt model/parameter uncertainty, sampling uncertainty và Monte Carlo error. Vì sao chạy một triệu mô phỏng không sửa selection bias của mẫu khảo sát?

**Bài 30 — Báo cáo go/no-go.** Viết 6–8 câu cho lãnh đạo tóm tắt quyết định không test, test với 5 triệu, EVPI/EVSI, chính sách theo tín hiệu, điều kiện validity và bằng chứng nhân quả còn thiếu.

## 29. Đáp án và tự đối chiếu

1. **Launch/Keep**, trạng thái **H/L**, **một kỳ quyết định**, payoff chênh so Keep tính **triệu VND**; thông tin phải đến trước deadline.
2. `0.40+0.60=1`. Nếu mô hình bỏ trạng thái có thật, posterior/payoff/EVPI và mọi khuyến nghị có thể sai dù bảng cộng đủ 1.
3. `EV(Launch)=0.4(120)+0.6(-40)=48-24=\boxed{24}`; Keep `0`; chọn **Launch**.
4. `\max_aE[U(a,S)]` chọn một hành động **khi chưa biết S**. `E[\max_aU(a,S)]` chọn theo **trạng thái S đã biết**; biểu thức sau là perfect-information value.
5. **H → Launch** để được `+120` thay vì 0; **L → Keep** để tránh `−40`.
6. `V_{\mathrm{perfect}}=0.4(120)+0.6(0)=48`; `EVPI=48-24=\boxed{24}` triệu. Đây là **expected incremental value**, không phải khoản tiền bảo đảm.
7. `P(+\mid H)=0.80` là test sensitivity khi H đúng; `P(H\mid+)` phải dùng Bayes. `P(-\mid H)=0.20`, `P(-\mid L)=0.70`.
8. `P(H,+)=0.4(0.8)=\boxed{0.32}`.
9. `P(L,+)=0.6(0.3)=\boxed{0.18}`; `P(+)=0.32+0.18=\boxed{0.50}`.
10. `P(H,-)=0.4(0.2)=0.08`, `P(L,-)=0.6(0.7)=0.42`; `P(-)=\boxed{0.50}`.
11. `P(H\mid+)=0.32/0.50=\boxed{0.64}`; `P(L\mid+)=\boxed{0.36}`.
12. `P(H\mid-)=0.08/0.50=\boxed{0.16}`; `P(L\mid-)=\boxed{0.84}`. Likelihood phải dựa trên định nghĩa H/L nhất quán, population có thể áp dụng, đúng thời điểm và không bị leakage.
13. `0.64(120)+0.36(-40)=76.8-14.4=\boxed{62.4}`; chọn **Launch**.
14. `0.16(120)+0.84(-40)=19.2-33.6=\boxed{-14.4}`; chọn **Keep** với EV 0.
15. Nếu Launch ở cả hai kết quả, hành động **không phụ thuộc tín hiệu**, bỏ qua giá trị thay đổi quyết định; chính sách tối ưu phải chọn từng action sau mỗi tín hiệu.
16. `V_{\mathrm{sample}}=0.5(62.4)+0.5(0)=\boxed{31.2}` triệu, **chưa trừ** phí test.
17. `EVSI=31.2-24=\boxed{7.2}`; `0≤7.2≤EVPI(24)`. Một test miễn phí có thể bị bỏ qua nên EVSI của **policy tối ưu** không âm; nếu policy bị ép làm hành động sai, kết quả có thể kém nhưng đó không phải EVSI tối ưu.
18. `V_{\mathrm{net,test}}=31.2-5=\boxed{26.2}`; tăng thêm `26.2-24=\boxed{+2.2}` triệu.
19. Break-even test fee = **7,2 triệu VND**. Nếu fee **8**, net incremental `7.2-8=-0.8` → **không test** theo EV.
20. Phí + delay `=5+4=9`; net incremental `7.2-9=\boxed{-1.8}` triệu → không test, giả sử chưa tính trễ ở payoff.
21. `EV(Launch\mid q)=160q-40`, Launch tốt hơn khi `q>40/160=\boxed{0.25}`. Prior 0.4 và posterior positive 0.64 → Launch; negative 0.16 → Keep.
22. Không test regret `0.6(40)=\boxed{24}`. Sau test regret `0.18(40)+0.08(120)=7.2+9.6=\boxed{16.8}`. Chênh `24-16.8=\boxed{7.2}=EVSI`.
23. `P(H\mid+)=0.24/0.42≈\boxed{0.5714}`; `P(H\mid-)=0.16/0.58≈\boxed{0.2759}`. Cả hai `>0.25`, nên Launch mọi nhánh; `EVSI=\boxed{0}`.
24. Positive: joint H+ `0.36` và L+ `0.06`, giá trị `0.36(120)+0.06(-40)=43.2-2.4=\boxed{40.8}`; negative → Keep. `EVSI=40.8-24=\boxed{16.8}` triệu.
25. Với prior H=0.2, không test Keep EV0, test chọn Launch chỉ positive, `EVSI=\boxed{9.6}`. Với prior H=0.8, ngay cả test negative posterior `0.16/0.30≈0.5333>0.25`, luôn Launch, `EVSI=\boxed{0}`. Đây là **hai priors thay thế**, không phải hai quyết định được thực hiện đồng thời.
26. Sensitivity `80/100=\boxed{0.80}`, FPR `30/100=\boxed{0.30}`. Mẫu đánh giá có 50% H **do phân tầng chủ đích**, không ước lượng prevalence/prior của population mục tiêu.
27. Với `X=x`, posterior `Beta(2+x,4-x)`, mean `(2+x)/6`. `x=0:1/3`; `x=1:1/2`; `x=2:2/3`.
28. EV Send nếu `x=0` là `1000/3-400≈-66.67` nên chọn không Send; `x=1` EV 100 và `x=2` EV `1000(2/3)-400≈266.67`. `V_{\mathrm{sample}}=0.3(0)+0.4(100)+0.3(266.67)=\boxed{120}` nghìn. Baseline 100 nghìn → **EVSI=20 nghìn**; perfect 151.2 → **EVPI=51.2 nghìn**. Phí 25 nghìn → net incremental **−5 nghìn** nên không khảo sát theo EV.
29. **Model uncertainty:** prior/payoff/likelihood hoặc giả định sai; **sampling uncertainty:** dữ liệu khảo sát hữu hạn/thiên lệch lấy mẫu; **MC error:** số draw mô phỏng hữu hạn. Tăng draw chỉ giảm **MC error có điều kiện trên mô hình**, không bổ sung người thực hay sửa sampling bias.
30. Một báo cáo tốt nêu **Launch ngay EV +24 triệu**, test likelihood `0.80/0.30`, posterior `0.64/0.16` và policy **positive→Launch, negative→Keep**. Nêu `EVPI=24`, `EVSI=7.2`, phí `5`, net incremental `+2.2` triệu, kiểm deadline/likelihood và quyền người dùng. Chỉ gọi đây là **khuyến nghị có điều kiện dựa trên giả định**, không suy pilot/survey đã chứng minh hiệu ứng nhân quả của Launch.

## 30. Ghi nhớ

- **Đánh giá giá trị thông tin bắt đầu từ quyết định**: action set, states, prior, payoff, utility, deadline và các ràng buộc không thể bỏ qua.
- Khi chưa biết trạng thái, chọn `\max_aE[U(a,S)]`; với thông tin hoàn hảo, giá trị là `E[\max_aU(a,S)]`. Chênh lệch là **EVPI**, không phải doanh thu chắc chắn.
- Với tín hiệu không hoàn hảo, dùng Bayes xác định `P(s\mid t)`, tối ưu hành động **sau mỗi tín hiệu**, lấy trung bình trước phí và trừ giá trị hiện tại để được **EVSI**.
- Ca minh họa **Launch/Keep** có prior H 0,40, payoff Launch `+120/-40` triệu: **không test EV=24**, **perfect EV=48**, **EVPI=24**, **test EV=31,2**, **EVSI=7,2**.
- Nếu phí test là **5 triệu**, expected net incremental value là **+2,2 triệu**. Với phí 8 triệu, việc mua test **không** có lợi ích ròng dương theo mô hình.
- Ngưỡng Launch là `P(H)>0.25`. Một test có thể cải thiện dự báo nhưng **EVSI bằng 0** nếu kết quả nào cũng cho cùng hành động.
- Không nhầm **sensitivity `P(+\mid H)`** với **posterior `P(H\mid+)`**; prior có thể khác tỉ lệ trạng thái của mẫu đánh giá được phân tầng.
- **Expected regret** kiểm chéo giá trị thông tin: từ 24 xuống 16,8 nghĩa giảm regret 7,2 triệu, bằng EVSI.
- Ví dụ **Beta–Binomial độc lập** có prior `Beta(2,2)`, hai phản hồi, **EVSI=20 nghìn** và **EVPI=51,2 nghìn VND**; không cộng với kết quả ca Launch/Keep tính triệu.
- EVSI là **giá trị trước phí**, khác **giá trị ròng**; chi phí gồm tiền, thời gian, mất cơ hội, ảnh hưởng pilot và dữ liệu phải được thu thập hợp lệ.
- Mô phỏng Python/R/SQL giúp kiểm logic, nhưng **không chứng minh** prior, likelihood, payoff hoặc tác động nhân quả đúng. Cần đối soát nguồn, hiệu chuẩn, sensitivity và kiểm quyết định sau triển khai.
- Thông tin chỉ thực sự hữu ích nếu **đến đúng lúc, đủ tin cậy và người có quyền có thể làm khác đi khi thấy kết quả**. Nếu chưa mô tả được hành động thay đổi, hãy thiết kế lại câu hỏi thu thập.







