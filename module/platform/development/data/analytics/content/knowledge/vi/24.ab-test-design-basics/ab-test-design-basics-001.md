# Chuyển giả thuyết kinh doanh thành thiết kế thử nghiệm

> **Chương:** Thiết kế A/B test cơ bản  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** chuyển một ý tưởng thay đổi sản phẩm thành câu hỏi nhân quả có thể kiểm chứng; xác định quần thể, đơn vị ngẫu nhiên hóa, phương án đối chứng, KPI chính, mức cải thiện tối thiểu, cỡ mẫu, thời gian đo và quy tắc quyết định; lập kế hoạch kiểm soát chất lượng, phân tích thống kê và rủi ro trước khi chạy A/B test.

## 1. Từ câu “hãy thử giao diện mới” đến câu hỏi có thể kiểm định

Giả sử đội sản phẩm đề xuất **giao diện thanh toán B**, làm rõ tổng chi phí và nút hoàn tất đơn, thay cho giao diện hiện hành **A**. Người phụ trách đặt mục tiêu: **“B giúp nhiều người hoàn tất mua hàng hơn mà vẫn mang lại lợi ích ròng.”**

Đây là **giả thuyết kinh doanh**, chưa phải một thiết kế thử nghiệm. Để kiểm định, nhóm phải thống nhất:

- **Ai** được áp dụng B, tính một người hay một phiên?
- **B khác A ở đâu**, và các thành phần khác có được giữ ổn định?
- **Chuyển đổi** được định nghĩa thế nào và đo trong thời gian bao lâu?
- **Cải thiện bao nhiêu** mới đáng để triển khai?
- **Bao nhiêu người dùng** và phân bổ trong thời gian nào?
- **Kết quả nào** đủ để ra quyết định, khi nào phải dừng vì an toàn hoặc lỗi dữ liệu?

Một phép so sánh “trước khi triển khai B so với sau khi triển khai B” thường không đủ để kết luận nhân quả: mùa vụ, nguồn truy cập, chiến dịch marketing và tình trạng hệ thống có thể thay đổi cùng lúc. **Ngẫu nhiên hóa A/B** giúp tạo đối chứng **đồng thời**, nhưng hiệu lực của kết luận còn phụ thuộc việc thực thi, đo lường và phân tích có đúng hay không.

### 1.1. Bản dịch một câu kinh doanh thành bộ quyết định

| Thành phần | Câu hỏi phải chốt | Quyết định minh họa của bài |
|:--|:--|:--|
| Câu hỏi nhân quả | Nếu người đủ điều kiện nhận B thay A thì có thay đổi gì? | Thay đổi **xác suất hoàn tất mua** trong bảy ngày. |
| Tổng thể mục tiêu | Ai có cơ hội nhận A hoặc B? | Người dùng đủ điều kiện bắt đầu luồng thanh toán trong kỳ thử nghiệm. |
| Đơn vị phân bổ | Một người, phiên, cửa hàng hay khu vực? | **Một người dùng**, gán ổn định một phương án. |
| Can thiệp | Cụ thể B khác A ra sao? | Cách trình bày tổng chi phí và nút hoàn tất; nội dung A được giữ nguyên. |
| KPI chính | Một chỉ số duy nhất dùng để tuyên bố thành công? | **Tỷ lệ người hoàn tất đơn trong 7 ngày** sau thời điểm đủ điều kiện. |
| Mức đáng phát hiện | MDE/hiệu ứng tối thiểu cần thiết để thiết kế cỡ mẫu? | **+2 điểm phần trăm (pp)** trên nền dự kiến 10%. |
| Thiết kế | Tỷ lệ và cơ chế randomization? | **50/50** theo người dùng, cùng cửa sổ thời gian. |
| Rủi ro | Điều gì không được xấu đi? | Lỗi thanh toán, hoàn tiền, độ trễ, khiếu nại; ngưỡng giám sát định trước. |
| Quyết định | Khi nào giữ A, mở rộng B hoặc thu thập thêm? | Xem cả **ước lượng, độ bất định, ROI, an toàn và chất lượng dữ liệu**. |

**Nguyên tắc:** viết rõ các trường trên **trước khi nhìn kết quả**. Việc đổi KPI, lọc thêm phân khúc hoặc chuyển kiểm định hai phía thành một phía sau khi thấy p-value là một phần của **lựa chọn hậu nghiệm** có thể làm sai lệch tỷ lệ báo động giả.

## 2. Đặt giả thuyết thống kê đúng với mục tiêu kinh doanh

Gọi:

- `p_A`: xác suất hoàn tất mua trong bảy ngày nếu một người thuộc tổng thể mục tiêu được **phân bổ vào A**;
- `p_B`: xác suất tương ứng nếu được **phân bổ vào B**;
- `\Delta=p_B-p_A`: thay đổi **tuyệt đối** xác suất chuyển đổi.

Khi `\Delta=0,02`, B tăng **2 điểm phần trăm** so với A. Nếu nền A là 10%, đây đồng thời là mức tăng **20% tương đối** (`0,02/0,10=20\%`), nhưng **2 pp và 20% không phải cùng đơn vị**.

### 2.1. Một câu hỏi nhân quả và ba tầng quyết định

1. **Tác động có khác 0 không?** — Phục vụ kiểm định `H_0:\Delta=0` so với `H_1:\Delta\ne0`.
2. **Tác động có đủ lớn về kinh doanh không?** — Phục vụ so sánh `\Delta` với ngưỡng hòa vốn và mức tăng mong muốn.
3. **Có nên triển khai không?** — Cần thêm chi phí, an toàn, khả năng vận hành, độ tin cậy và khả năng suy rộng.

Không dùng một câu “`p<0,05`” thay cả ba câu hỏi. Một tác động có ý nghĩa thống kê vẫn có thể **không đủ bù chi phí**, trong khi một ước lượng tác động lớn nhưng khoảng tin cậy rất rộng có thể chưa phù hợp để mở rộng toàn bộ.

### 2.2. Lựa chọn kiểm định chính

Trong ví dụ, nhóm chọn **kiểm định hai phía** ở `\alpha=0,05` để phát hiện **cả cải thiện lẫn suy giảm**:

\[
H_0:p_B-p_A=0,\qquad
H_1:p_B-p_A\ne0.
\]

Nếu mục tiêu xác nhận riêng rằng B **tốt hơn** A, nhóm có thể lên kế hoạch **một phía** trước khi thu thập và xem dữ liệu. Nhưng vì B có thể làm luồng thanh toán tệ hơn, việc chốt một kiểm định hai phía cùng chỉ số an toàn có lý do kinh doanh. **Không được đổi phía dựa trên dấu kết quả sau phân tích**.

**Phân biệt ngưỡng thống kê và MDE:** `\alpha=5\%` là mức lỗi loại I danh nghĩa của phép kiểm định theo các giả định; MDE **2 pp** là mức hiệu ứng nhóm muốn có khả năng phát hiện với power mục tiêu. MDE **không** phải p-value và cũng **không** có nghĩa mọi kết quả nhỏ hơn 2 pp đều là 0.

## 3. Xác định đúng tổng thể, đơn vị và thời điểm bắt đầu quan sát

### 3.1. Người nào được tính vào thử nghiệm?

**Giả định minh họa:** một người đủ điều kiện khi bắt đầu luồng thanh toán lần đầu trong kỳ chạy A/B, không thuộc nhóm thử nghiệm xung đột, và có khóa người dùng/định danh đủ ổn định để giữ nguyên phương án.

| Trường | Cách hiểu trong kế hoạch |
|:--|:--|
| `user_id` | Định danh ổn định dùng để ngẫu nhiên hóa và khử trùng. |
| `eligible_at` | Timestamp **lần đủ điều kiện đầu tiên**, chốt trước kết quả. |
| `variant_assigned` | A hoặc B do hệ thống randomization cấp. |
| `assignment_id` | Khóa sự kiện phân bổ, kiểm tra một người không được gán mâu thuẫn. |
| `variant_exposed` | Phương án người dùng **thực thấy**, để kiểm tra tuân thủ. |
| `completed_order_at` | Thời điểm đơn hoàn tất hợp lệ; dùng tính kết quả trong bảy ngày. |
| `is_converted_7d` | `1` nếu có ít nhất một đơn hợp lệ trong [`eligible_at`, `eligible_at+7 ngày`); nếu không, `0` khi đã đủ theo dõi. |

Một người có thể mở trang thanh toán mười lần nhưng **chỉ được tính một đơn vị ngẫu nhiên hóa và một kết quả nhị phân** trong chỉ số chính. Nếu randomization theo phiên rồi phân tích như người độc lập, cùng người có thể thấy cả A/B, tạo **nhiễm chéo** và sai mức độc lập.

### 3.2. “Được phân bổ B” không đồng nghĩa “thực sự thấy B”

Phân biệt:

- **Assignment:** người dùng được chỉ định B/A — dữ liệu do randomizer cung cấp.
- **Exposure:** người dùng thực sự nhìn thấy thành phần B/A — sự kiện client/server, có thể thiếu vì tải trang lỗi.
- **Outcome:** chuyển đổi — phải đo bằng cùng quy tắc cho hai phương án.

Nếu 5% người được phân bổ B không nhìn thấy B vì lỗi render, việc **chỉ giữ người đã thấy B** có thể làm mất tính ngẫu nhiên do điều kiện lọc phát sinh **sau phân bổ**. KPI chính trong bài sẽ được ước lượng theo **intention-to-treat (ITT)**: so kết quả theo `variant_assigned` cho mọi người đã đủ điều kiện, trong phạm vi có dữ liệu kết quả hợp lệ.

Muốn ước lượng tác động của **thực nhận B** cần thiết kế và giả định khác; không đơn giản lọc theo `variant_exposed` rồi gọi đó là hiệu ứng ngẫu nhiên hóa.

### 3.3. Quy tắc khóa và thời gian cần có trước khi chạy

- Một người đủ điều kiện **chỉ một lần** ở kỳ đo chính.
- Gán A/B **ổn định** giữa thiết bị/phiên khi khả thi; nếu định danh không ổn định, ghi rủi ro.
- Ngày cuối tuyển người **không phải ngày cuối hoàn tất kết quả**: cần chờ đủ **bảy ngày** để nhãn `is_converted_7d` không thiên lệch vì đến muộn.
- Quy định rõ múi giờ, cách xác định giao dịch thành công/hoàn/hủy, sự kiện đến muộn, ID đơn trùng.
- Nếu người dùng bị mất theo dõi, **không tự gán họ `0`** trừ khi quy tắc dữ liệu và thời gian đo thực sự cho phép kết luận không chuyển đổi.

## 4. Tạo hai phương án có thể so sánh

### 4.1. Mô tả đúng can thiệp

Trong thiết kế chính, **A** là luồng thanh toán hiện hành. **B** chỉ khác cách trình bày tổng chi phí và nút hoàn tất. Giá hàng, phí giao thực thu, khuyến mại, thời gian xác nhận và các bước sau thanh toán **không chủ ý thay đổi**.

Nếu trong khi chạy đội sản phẩm đồng thời giảm giá chỉ cho B, thử nghiệm đo tác động **gói thay đổi giao diện + giá**, không thể tách riêng tác động của giao diện. Muốn hiểu thành phần nào gây hiệu ứng, phải thiết kế thêm các arm/factorial experiment phù hợp và tính cỡ mẫu cho nhiều so sánh.

### 4.2. Ngẫu nhiên hóa theo đơn vị phù hợp

Trong bài, mỗi `user_id` được phân ngẫu nhiên 50/50 và duy trì gán nhất quán. Cách triển khai thường dùng hashing ổn định có *salt* dành riêng cho thử nghiệm; kết quả phải được kiểm tra phân bổ thực tế và tính ổn định, không chọn biến thể dựa trên kết quả mua.

```mermaid
flowchart TD
    A["Người dùng bắt đầu thanh toán lần đầu"] --> B{"Đủ điều kiện theo quy tắc trước thử nghiệm?"}
    B -->|"Không"| C["Không vào mẫu A/B chính"]
    B -->|"Có"| D["Randomizer: gán ổn định A/B theo user_id"]
    D --> E["A: giao diện hiện hành"]
    D --> F["B: giao diện đề xuất"]
    E --> G["Đo chuyển đổi cùng cửa sổ 7 ngày"]
    F --> G
    G --> H["Đối soát dữ liệu, kiểm tra an toàn/SRM"]
    H --> I["Ước lượng ITT, CI, lợi ích và quyết định"]
```

**Đặc biệt:** nếu một người có thể tác động đến quyết định của nhiều người khác (giới thiệu bạn bè, nhóm mua chung), hoặc nếu nút thắt công suất của cửa hàng khiến nhóm A chịu ảnh hưởng từ B, giả định **không can thiệp chéo** có thể không còn đúng. Khi đó cần cân nhắc randomization theo cụm, khu vực, cửa hàng hoặc thời gian, đồng thời **tính sai số chuẩn và cỡ mẫu theo cụm**, không sao chép công thức độc lập theo người dưới đây.

## 5. Chốt KPI chính và chỉ số giám sát (guardrails)

### 5.1. Một KPI chính rõ tử số, mẫu số

**KPI chính:** tỷ lệ chuyển đổi trong bảy ngày theo **nhóm được phân bổ**.

\[
\widehat p_g=
\frac{\#\{\text{người dùng đủ điều kiện được gán }g
\text{ và hoàn tất ≥1 đơn trong 7 ngày}\}}
{\#\{\text{người dùng đủ điều kiện được gán }g\}},
\quad g\in\{A,B\}.
\]

Phải chốt tình huống được gán B nhưng không xem được giao diện: nếu vẫn đủ điều kiện và kết quả được ghi nhận, người đó vẫn thuộc **nhóm B theo ITT**.

### 5.2. Chỉ số thứ cấp và guardrail

| Loại | Chỉ số | Mục đích | Quy tắc cần bổ sung |
|:--|:--|:--|:--|
| **Chính** | Tỷ lệ người chuyển đổi trong 7 ngày | Trả lời giả thuyết tăng trưởng chính. | Chốt trước cách xử lý thời gian, đơn hợp lệ, mẫu số. |
| Thứ cấp | Doanh thu/biên đóng góp theo người đủ điều kiện | Xem giá trị kinh tế, không chỉ số đơn. | Trừ chi phí biến đổi theo định nghĩa tài chính. |
| Thứ cấp | Thời gian hoàn tất thanh toán | Kiểm tra trải nghiệm. | Phải xác định xử lý người bỏ dở; chỉ xem người thành công gây selection. |
| **Guardrail** | Tỷ lệ lỗi thanh toán | Ngăn tăng chuyển đổi đi kèm lỗi nghiêm trọng. | Ngưỡng cảnh báo và quy tắc dừng đã chốt. |
| **Guardrail** | Hoàn/hủy đơn hoặc khiếu nại | Phát hiện tác hại sau chuyển đổi. | Cửa sổ theo dõi đủ dài và nguồn dữ liệu đầy đủ. |
| **Guardrail** | Độ trễ/độ ổn định ứng dụng | Ngăn trải nghiệm suy giảm. | Kế hoạch giám sát phân khúc/thiết bị. |

Nếu thử 15 KPI rồi chỉ công bố KPI có p-value nhỏ nhất, rủi ro **nhiều kiểm định (*multiplicity*)** tăng. Cần phân biệt một KPI chính để kết luận xác nhận với các KPI thứ cấp khám phá, và có **kế hoạch điều chỉnh** khi nhiều tuyên bố xác nhận cùng được đưa ra.

**Guardrail không nên được diễn giải “p>0,05, tức không có hại”.** Không bác bỏ khác biệt không chứng minh an toàn; nếu cần bảo đảm “không xấu đi quá ngưỡng”, hãy thiết kế bài toán non-inferiority hoặc biên an toàn và cỡ mẫu phù hợp.

## 6. Từ mức cải thiện mong muốn đến cỡ mẫu

### 6.1. Chốt giả định lập kế hoạch

Nhóm ước tính trước thử nghiệm:

- Tỷ lệ chuyển đổi nền A là `p_A=0,10` (**10%**), dựa trên dữ liệu lịch sử đã kiểm tra.
- Mức tăng đáng để thiết kế phát hiện: `\delta_{\mathrm{MDE}}=0,02` (**+2 pp**), tương ứng `p_B=0,12`.
- Kiểm định **hai phía**, mức ý nghĩa `\alpha=0,05`.
- Sức mạnh thống kê mục tiêu **power = 80%** tại hiệu ứng `\delta=0,02`.
- Ngẫu nhiên hóa **1:1**, các người dùng độc lập theo giả định tính cỡ mẫu.
- Mỗi người có nhãn chuyển đổi đầy đủ, không có phân bổ theo cụm, và mô hình xấp xỉ chuẩn cho hai tỷ lệ đủ phù hợp.

**MDE không phải số buộc thử nghiệm phải đạt.** Nó là một **giả định để chọn cỡ mẫu** sao cho nếu hiệu ứng thật có độ lớn đã chọn, xác suất bác bỏ null gần mức power dự kiến. Nếu hiệu ứng thật nhỏ hơn, thử nghiệm có thể thiếu khả năng phát hiện; nếu lớn hơn, power thường tăng.

### 6.2. Công thức xấp xỉ cho hai tỷ lệ độc lập, hai phía

Đặt `\bar p=(p_A+p_B)/2`; với số người bằng nhau trên mỗi arm, một công thức kế hoạch thông dụng:

\[
n_{\text{mỗi arm}}\approx
\frac{
\left[
z_{1-\alpha/2}\sqrt{2\bar p(1-\bar p)}
+z_{1-\beta}\sqrt{p_A(1-p_A)+p_B(1-p_B)}
\right]^2
}{(p_B-p_A)^2}.
\]

Ở đây `\beta=0,20` (power = 80%), `z_{0.975}≈1,96`, `z_{0.80}≈0,842`; `n` là **số người đủ điều kiện có kết quả theo dõi hoàn tất** trên mỗi arm.

```text
p_A = 0,10; p_B = 0,12; p_bar = 0,11; delta = 0,02.

sqrt(2 × 0,11 × 0,89) ≈ 0,44249.
sqrt(0,10 × 0,90 + 0,12 × 0,88) ≈ 0,44227.

n ≈ [1,95996 × 0,44249 + 0,84162 × 0,44227]^2 / 0,02^2
  ≈ 3.841 người/arm.

Lập kế hoạch làm tròn lên thành 4.000 người/arm
→ tổng 8.000 người có kết quả hoàn tất.
```

Con số **~3.841/arm** là **xấp xỉ theo các giả định được khai báo**, không phải cỡ mẫu chính xác cho mọi phương pháp kiểm định, tỷ lệ phân bổ hoặc thử nghiệm có phân cụm. Có thể dùng công cụ power chuyên dụng và kiểm tra độ nhạy các giả định trước khi duyệt thử nghiệm.

### 6.3. Cửa sổ thời gian, thiếu dữ liệu và chu kỳ tuần

Nếu tỷ lệ đủ dữ liệu kết quả dự kiến chỉ **90%**, cách tính số người cần đưa vào **theo tỷ lệ số học** là:

```text
Cần 4.000 người có kết quả đầy đủ/arm.
Nếu chỉ 90% có kết quả đầy đủ:
  4.000 / 0,90 ≈ 4.444,44 → 4.445 người/arm.
Tổng dự kiến đưa vào ≈ 8.890 người.
```

Tuy nhiên, **tăng cỡ mẫu không sửa thiên lệch do mất dữ liệu có chọn lọc**. Nếu người gặp lỗi thanh toán ở B có kết quả bị mất nhiều hơn, thiếu dữ liệu có thể liên quan chính KPI. Cần đối soát **lý do thiếu**, giữ cấu trúc ITT, đo theo các nguồn có thể tin cậy và thực hiện phân tích độ nhạy phù hợp.

Không tính một người mới vào hôm nay là “không chuyển đổi trong bảy ngày” ngay tối nay. Kế hoạch thời gian phải có **giai đoạn tuyển mẫu** và **giai đoạn chờ kết quả chín đủ bảy ngày**, cộng độ trễ xử lý dữ liệu. Cũng nên xem ảnh hưởng ngày trong tuần, chiến dịch marketing và phát hành ứng dụng để tránh quan sát chỉ một ngày quá đặc thù.

### 6.4. Nếu thay đổi từ 50/50 sang 90/10?

Phân bổ lệch có thể giảm rủi ro trải nghiệm, nhưng với **cùng tổng mẫu** thông tin về chênh lệch hai arm thường kém hơn nếu một arm quá nhỏ. Sai số chuẩn của hai tỷ lệ độc lập xấp xỉ:

\[
SE(\widehat p_B-\widehat p_A)
=\sqrt{\frac{\widehat p_B(1-\widehat p_B)}{n_B}
+\frac{\widehat p_A(1-\widehat p_A)}{n_A}}.
\]

Đừng tự dùng mẫu số `n_A=n_B=4.000` nếu quyết định phân bổ 90/10. Cần **tính lại power và rủi ro** theo tỷ lệ phân bổ thật. Nếu phân bổ thay đổi thích nghi trong thời gian thử nghiệm, thiết kế và cách ước lượng/độ bất định cũng cần phù hợp với quy tắc đó.

## 7. Bản hợp đồng đo lường trước khi thử

Một bảng sự kiện có thể chứa rất nhiều dòng nhưng thiếu những thông tin cốt lõi. Bài thực hành dùng cấu trúc dữ liệu logic:

| Trường | Grain hoặc nguồn | Kiểm tra bắt buộc |
|:--|:--|:--|
| `user_id` | Một người dùng duy nhất | Không trống, không trùng trong tập phân bổ chính. |
| `assigned_variant` | Một giá trị A/B từ randomizer | Cùng người không bị đảo arm, giá trị hợp lệ. |
| `assigned_at` | Timestamp phân bổ | Thuộc thời gian tuyển mẫu, có múi giờ xác định. |
| `eligible_at` | Timestamp lần đủ điều kiện | Không xác định theo hành vi **sau can thiệp**. |
| `exposure_variant` | Log phương án thực hiển thị | Dùng để chẩn đoán tuân thủ, không làm mẫu số ITT mặc định. |
| `order_id` | Khóa giao dịch | Không nhân đôi từ join trạng thái giao dịch. |
| `order_completed_at` | Timestamp hoàn tất đơn hợp lệ | Được so với cửa sổ bảy ngày từ mốc `eligible_at`. |
| `outcome_finalized_at` | Mốc kết quả đã hoàn tất | Đủ trễ dữ liệu theo quy trình, không kết luận quá sớm. |

**Những đối soát nên tự động hóa:**

1. Số `user_id` duy nhất bằng tổng số người ở A+B.
2. Một `user_id` có **đúng một** arm, kể cả khi người đó có nhiều sự kiện exposure.
3. Thời điểm **eligible/assigned** không dựa vào việc đã chuyển đổi hay chưa.
4. Chuyển đổi chỉ ghi một lần theo người, dù có nhiều đơn trong cửa sổ.
5. Người chưa đủ bảy ngày quan sát được phân loại là **chưa hoàn tất follow-up**, không tự ép thành `0`.
6. Lượng thiếu outcome, trễ sự kiện, tỷ lệ lỗi tracking được kiểm tra **theo arm và theo phiên bản ứng dụng**.
7. Nếu có lọc bot/test accounts, quy tắc phải được **định nghĩa trước**, dùng nhất quán và không chọn theo kết quả.

**Không thu thập dữ liệu cá nhân không cần thiết** chỉ để phân tích A/B. Giữ khóa định danh và log trong phạm vi quyền truy cập phù hợp, tách tập phân tích khỏi dữ liệu nhạy cảm khi có thể.

## 8. Kế hoạch kiểm tra thử nghiệm trước khi đọc hiệu quả

### 8.1. Kiểm tra sample ratio mismatch (SRM)

Với randomization 50/50, kỳ vọng gần một nửa số người được phân bổ cho mỗi arm. **SRM** là hiện tượng số người thực ở mỗi arm lệch không hợp lý so với tỷ lệ mục tiêu theo một phép kiểm tra đã chốt.

Trong bộ **dữ liệu kết quả chính ở mục 9**, A có 4.000 người, B có 4.000 người — đúng 50/50. Nhưng nếu một đợt thử khác (độc lập, chỉ để minh họa lỗi) có:

```text
Tổng gán arm = 8.000.
Kỳ vọng với 50/50: A=4.000, B=4.000.
Quan sát: A=4.200, B=3.800.

Chi-square đối với số đếm gán arm:
  χ² = (4.200−4.000)²/4.000 + (3.800−4.000)²/4.000
     = 10 + 10 = 20, df=1.
p ≈ 0,0000077 dưới mô hình ngẫu nhiên đơn giản.
```

Mức lệch này rất đáng điều tra: lỗi randomizer, mất assignment log, lọc sau phân bổ, ID bị băm không ổn định, xung đột thử nghiệm hoặc rollout theo nền tảng. **Không được sửa bằng cách xóa bớt người trong arm lớn để số đếm trông cân bằng**.

SRM là **tín hiệu chẩn đoán**, không tự xác định nguyên nhân. Với phân bổ phân tầng, theo cụm, quota hoặc tỷ lệ thay đổi theo giai đoạn, phải dùng **kỳ vọng phù hợp thiết kế** thay vì áp máy móc tỷ lệ 50/50 toàn tập. **Đạt kiểm tra SRM không chứng minh randomization hoàn hảo.**

### 8.2. A/A test và kiểm tra công cụ đo

Trước một thay đổi lớn, có thể chạy **A/A test**: hai arm nhận cùng trải nghiệm A nhưng vẫn được gán và ghi nhận độc lập. A/A giúp phát hiện lỗi phân bổ, tracking, khác biệt hạ tầng, tỷ lệ dương tính giả bất thường và quy trình dừng sai. **Một lần A/A không có p-value nhỏ không chứng minh hệ thống đúng hoàn toàn**.

Đối chiếu dữ liệu kết quả theo nguồn server, kiểm tra khóa đơn hàng, đối soát doanh thu và tỷ lệ bỏ theo dõi giữa arm. Nếu B làm tăng lỗi mất event, một “uplift” đẹp có thể chỉ là sản phẩm của lỗi đo.

### 8.3. Giám sát trong thời gian chạy

Giám sát **độ khỏe kỹ thuật** (crash, thanh toán hỏng, log trễ, phân bổ sai, bảo mật) có thể và nên diễn ra liên tục. Nhưng việc **liên tục xem KPI chính rồi dừng ngay lúc p<0,05** với thiết kế cố định có thể làm sai kiểm soát lỗi loại I.

Nếu muốn xem hiệu quả giữa kỳ, hãy **chốt trước lịch nhìn dữ liệu, ngưỡng dừng và phương pháp tuần tự/alpha-spending hoặc kiểm định thích hợp**. Quyết định dừng vì nguy cơ an toàn khẩn cấp cần có quy trình riêng và ghi nhận minh bạch; không đánh tráo nó với kết luận thống kê xác nhận.

## 9. Ví dụ giả định: kết quả sau khi đạt cỡ mẫu

Giả sử thử nghiệm theo người đã hoàn thành; tất cả **8.000 người có kết quả bảy ngày đầy đủ**, không có biến thể chéo hoặc người bị nhân đôi. Đây là **bộ dữ liệu học tập độc lập** chứ không phải số liệu sản phẩm thật.

| Arm | Người đủ điều kiện được gán | Chuyển đổi trong 7 ngày | Không chuyển đổi | Tỷ lệ |
|:--|--:|--:|--:|--:|
| **A** — hiện hành | **4.000** | **400** | 3.600 | **10,00%** |
| **B** — đề xuất | **4.000** | **480** | 3.520 | **12,00%** |
| **Tổng** | **8.000** | **880** | **7.120** | **11,00%** |

### 9.1. Ước lượng điểm và cách đọc

\[
\widehat\Delta=\widehat p_B-\widehat p_A
=\frac{480}{4000}-\frac{400}{4000}
=0,12-0,10=0,02.
\]

**Kết quả:** B cao hơn A **+2 điểm phần trăm (pp)** trong bộ mẫu. Mức tăng tương đối so với tỷ lệ A là:

```text
Absolute lift = 12% − 10% = +2 pp.
Relative lift = (12% − 10%)/10% = +20%.
Chuyển đổi tăng thêm được quan sát trên mỗi 4.000 người:
  480 − 400 = +80 lượt.
```

**Đừng nhầm** `+80` với tác động nhân quả đã quan sát **trên cùng 4.000 người**. Hai arm gồm hai nhóm người khác nhau; `+80` là chênh số đếm ở hai nhóm cùng cỡ trong mẫu, còn tác động nhân quả trung bình được **ước lượng dựa trên randomization**.

### 9.2. Sai số chuẩn và khoảng tin cậy 95% (xấp xỉ Wald)

Với giả định người dùng độc lập và mẫu đủ lớn, SE không gộp cho chênh tỷ lệ:

\[
SE(\widehat\Delta)
\approx\sqrt{\frac{\widehat p_A(1-\widehat p_A)}{n_A}
+\frac{\widehat p_B(1-\widehat p_B)}{n_B}}.
\]

Thay số:

```text
SE ≈ sqrt(0,10×0,90/4.000 + 0,12×0,88/4.000)
   = sqrt(0,0000489)
   ≈ 0,006993 = 0,6993 pp.

95% CI hai phía xấp xỉ
  = 0,02 ± 1,96×0,006993
  ≈ [0,00629; 0,03371]
  ≈ [+0,63; +3,37] điểm phần trăm.
```

Đây là **khoảng Wald minh họa cho hai tỷ lệ độc lập**, không tự động phù hợp với dữ liệu cụm, thiết kế tuần tự, sự kiện hiếm hoặc mẫu nhỏ. Khi triển khai thực tế, cân nhắc các khoảng tỷ lệ/chênh tỷ lệ có đặc tính tốt hơn và phương pháp phương sai đúng với randomization.

### 9.3. Kiểm định H0: chênh lệch bằng 0

Với kiểm định z hai tỷ lệ, thống kê dưới `H_0:p_A=p_B` dùng tỷ lệ gộp:

\[
\widehat p_{\mathrm{pool}}=\frac{x_A+x_B}{n_A+n_B}
=\frac{400+480}{8000}=0,11.
\]

\[
SE_{H_0}
=\sqrt{\widehat p_{\mathrm{pool}}
(1-\widehat p_{\mathrm{pool}})
\left(\frac1{n_A}+\frac1{n_B}\right)}.
\]

```text
SE_H0 = sqrt(0,11×0,89×(1/4.000+1/4.000))
      ≈ 0,006996.

z = (0,12−0,10)/0,006996 ≈ 2,859.
p hai phía ≈ 0,0043.
```

Với `\alpha=0,05` và **kế hoạch kiểm định hai phía cố định**, p-value xấp xỉ `0,0043` nhỏ hơn 0,05, nên dữ liệu **có bằng chứng bác bỏ `H_0`** theo mô hình và thiết kế nêu ra. Kết quả này nhất quán với CI 95% xấp xỉ nằm phía trên 0.

**Không kết luận:** có “99,57% xác suất B tốt hơn” từ `1-p`. P-value không phải xác suất hậu nghiệm rằng giả thuyết đúng/sai.

### 9.4. Kết quả thống kê chưa phải quyết định kinh doanh

Giả sử kế hoạch tài chính riêng cho **100.000 người đủ điều kiện mỗi tháng** sau rollout:

| Giả định kinh tế | Giá trị |
|:--|--:|
| Số người dùng mục tiêu tháng | **100.000** |
| Biên đóng góp tăng thêm trên **một chuyển đổi thực sự tăng thêm**, sau các chi phí biến đổi đã tính | **100.000 VND/chuyển đổi** |
| Chi phí tăng thêm của trải nghiệm B so với A, tính trên mỗi người đủ điều kiện | **1.000 VND/người** |
| Các yếu tố khác | Giả sử giữ nguyên, không có biến thiên lưu lượng và chi phí trong phép minh họa. |

Mức cải thiện tối thiểu để hòa vốn:

\[
\delta_{\mathrm{BE}}=\frac{1000}{100000}
=0,01=1\text{ điểm phần trăm}.
\]

Nếu tác động thật bằng ước lượng điểm **+2 pp** và vận chuyển được sang 100.000 người:

```text
Số chuyển đổi tăng thêm kỳ vọng = 100.000 × 0,02 = 2.000.
Biên đóng góp tăng thêm = 2.000 × 100.000 = 200 triệu VND.
Chi phí tăng thêm = 100.000 × 1.000 = 100 triệu VND.
Lợi ích ròng kỳ vọng theo ước lượng điểm ≈ +100 triệu VND/tháng.
```

**Nhưng** cận dưới CI hai phía cho uplift chỉ khoảng **+0,63 pp**, **thấp hơn ngưỡng hòa vốn +1 pp**. Do đó kết quả hiện tại tuy cho thấy bằng chứng khác 0 ở mức 5%, nhưng **chưa đủ để khẳng định với tiêu chuẩn bảo thủ tương ứng rằng mức tăng vượt ngưỡng hòa vốn 1 pp**. Nếu kế hoạch yêu cầu xác nhận một **superiority margin** `+1\text{ pp}` thì phải chốt giả thuyết/CI một phía hoặc phương pháp phù hợp từ đầu; không đổi mục tiêu hậu nghiệm để lấy kết luận mong muốn.

Với `N`, biên và chi phí **giả định cố định**, ánh xạ tuyến tính của **CI minh họa** vào lợi ích ròng cho khoảng xấp xỉ:

```text
Tại cận dưới uplift ≈ 0,00629:
  100.000 × (0,00629×100.000 − 1.000)
  ≈ −37,1 triệu VND.

Tại cận trên uplift ≈ 0,03371:
  100.000 × (0,03371×100.000 − 1.000)
  ≈ +237,1 triệu VND.
```

Đây không phải **khoảng dự báo lợi nhuận tháng tương lai** vì chưa tính sự ngẫu nhiên của doanh số, sai lệch cơ cấu người dùng, hoàn tiền, chi phí và khả năng B thay đổi khi triển khai toàn bộ.

**Kết luận hợp lý cho ví dụ:** có tín hiệu thống kê tích cực về chuyển đổi, nhưng quyết định rollout phải xem **tiêu chuẩn lợi ích đã chốt, guardrail, độ tin cậy của dữ liệu, chi phí và khả năng mở rộng**. Một thiết kế tốt không hứa “p nhỏ là triển khai ngay”.

## 10. Phân biệt ba nguồn bất định và sai lệch

| Nhóm vấn đề | Ví dụ | A/B randomization giải quyết tới đâu? |
|:--|:--|:--|
| **Dao động lấy mẫu/ngẫu nhiên hóa** | Hai arm tình cờ có tỷ lệ chuyển đổi khác nhau dù B không có hiệu ứng. | Kiểm định/CI dựa trên thiết kế lượng hóa phần bất định này, nếu giả định đúng. |
| **Đo lường và thực thi** | B mất log thanh toán, sai thời điểm, lặp ID, người dùng thấy sai arm. | Ngẫu nhiên hóa **không tự sửa**; cần QA dữ liệu và chẩn đoán. |
| **Giá trị nhân quả và suy rộng** | Người tham gia khác người rollout, spillover, thay đổi chiến dịch/thời gian. | RCT hỗ trợ so sánh **trong điều kiện thử**, không bảo đảm hiệu ứng chuyển nguyên sang bối cảnh khác. |

### 10.1. Giữ nguyên điều kiện khác, nhưng không thể kiểm soát tất cả bằng ý muốn

Thiết kế A/B giúp hai arm cùng đi qua **cùng khoảng thời gian**, giảm lo ngại trước/sau về mùa vụ. Tuy nhiên, nếu có một chiến dịch chỉ hướng tới một arm hoặc hệ thống B hoạt động tệ trên thiết bị cũ, tác động **thực tế đo được** có thể phản ánh cả những tương tác đó. Cần diễn giải đúng can thiệp đã triển khai, kiểm tra phân tầng trước khi suy rộng và tránh thay đổi sản phẩm giữa thử nghiệm mà không ghi nhận.

### 10.2. Có thể dùng phân tầng hoặc đồng biến trước can thiệp

Nếu khách mới và khách cũ có chuyển đổi nền rất khác nhau, có thể:

- **Phân tầng randomization** theo đặc điểm có trước can thiệp (ví dụ khách mới/cũ) để bảo đảm cơ cấu dự kiến;
- Dùng điều chỉnh hồi quy hoặc phương pháp giảm phương sai (**CUPED**) đã lên kế hoạch với biến đo **trước can thiệp** và tính phương sai phù hợp;
- Báo hiệu ứng theo phân khúc với khoảng bất định và kiểm soát việc thử nhiều giả thuyết.

Không điều chỉnh theo một biến **sau khi thấy B** như “đã nhấp nút thanh toán” nếu mục tiêu là **tổng tác động** của B: đó có thể là biến trung gian và gây sai estimand. Cũng không chọn phân khúc thắng cuộc sau khi xem kết quả rồi gọi là kết luận xác nhận ban đầu.

## 11. Python: từ thông số kế hoạch đến đánh giá kết quả

Ví dụ sử dụng `pandas`, `numpy` và `scipy`. Toàn bộ số liệu là giả định và được tạo trong bộ nhớ; mã nhằm giúp người học **tự kiểm tra** các phép tính. **Không có tuyên bố mã đã được thực thi khi biên soạn bài**.

```python
from math import ceil, sqrt, isclose
import numpy as np
import pandas as pd
from scipy.stats import norm, chi2

# 1. Đầu vào kế hoạch chốt TRƯỚC khi thu thập.
baseline = 0.10
mde = 0.02
expected_treatment = baseline + mde
alpha = 0.05
power = 0.80
p_bar = (baseline + expected_treatment) / 2

z_alpha = norm.ppf(1 - alpha / 2)
z_power = norm.ppf(power)

n_exact_approx = (
    z_alpha * sqrt(2 * p_bar * (1 - p_bar))
    + z_power * sqrt(
        baseline * (1 - baseline)
        + expected_treatment * (1 - expected_treatment)
    )
) ** 2 / (mde ** 2)
n_min_approx = ceil(n_exact_approx)

assert 3840 < n_exact_approx < 3842
assert n_min_approx == 3841
target_per_arm = 4000   # Kế hoạch làm tròn tăng thêm.

# 2. Bộ dữ liệu kết quả giả định, một người tính một lần.
results = pd.DataFrame(
    [
        ("A", 4000, 400),
        ("B", 4000, 480),
    ],
    columns=["arm", "assigned_users", "converted_users"],
).set_index("arm")

assert set(results.index) == {"A", "B"}
assert results["assigned_users"].gt(0).all()
assert results["converted_users"].between(
    0, results["assigned_users"]
).all()
assert int(results["assigned_users"].sum()) == 8000
assert int(results["converted_users"].sum()) == 880

results["conversion_rate"] = (
    results["converted_users"] / results["assigned_users"]
)
n_a, n_b = results.loc["A", "assigned_users"], results.loc["B", "assigned_users"]
x_a, x_b = results.loc["A", "converted_users"], results.loc["B", "converted_users"]
p_a, p_b = results.loc["A", "conversion_rate"], results.loc["B", "conversion_rate"]
lift = p_b - p_a
relative_lift = lift / p_a
assert isclose(p_a, 0.10)
assert isclose(p_b, 0.12)
assert isclose(lift, 0.02)
assert isclose(relative_lift, 0.20)

# 3. Khoảng Wald hai phía 95% minh họa.
se_unpooled = sqrt(
    p_a * (1 - p_a) / n_a
    + p_b * (1 - p_b) / n_b
)
ci95 = (
    lift - z_alpha * se_unpooled,
    lift + z_alpha * se_unpooled,
)
assert isclose(se_unpooled, sqrt(0.0000489))
assert 0.0062 < ci95[0] < 0.0064
assert 0.0336 < ci95[1] < 0.0338

# 4. Kiểm định z hai tỷ lệ với phương sai gộp dưới H0.
p_pool = (x_a + x_b) / (n_a + n_b)
se_h0 = sqrt(p_pool * (1 - p_pool) * (1/n_a + 1/n_b))
z_stat = lift / se_h0
p_value_two_sided = 2 * norm.sf(abs(z_stat))
assert isclose(p_pool, 0.11)
assert 2.85 < z_stat < 2.87
assert 0.0042 < p_value_two_sided < 0.0044

# 5. Bài toán kinh doanh tuyến tính minh họa.
rollout_users = 100_000
margin_per_incremental_conversion = 100_000  # VND
incremental_cost_per_eligible_user = 1_000    # VND
break_even_lift = (
    incremental_cost_per_eligible_user
    / margin_per_incremental_conversion
)
estimated_net = rollout_users * (
    lift * margin_per_incremental_conversion
    - incremental_cost_per_eligible_user
)
assert isclose(break_even_lift, 0.01)
assert isclose(estimated_net, 100_000_000)
assert ci95[0] < break_even_lift < ci95[1]

# 6. Tình huống SRM KHÁC, để kiểm tra chất lượng phân bổ.
observed_assignment = np.array([4200, 3800])
expected_assignment = np.array([4000, 4000])
srm_chi2 = np.sum(
    (observed_assignment - expected_assignment) ** 2
    / expected_assignment
)
srm_p = chi2.sf(srm_chi2, df=1)
assert isclose(srm_chi2, 20.0)
assert srm_p < 0.00001

print(f"Cỡ mẫu xấp xỉ: {n_exact_approx:.1f} / arm")
print(results)
print(f"Uplift: {lift*100:.2f} pp ({relative_lift:.2%} tương đối)")
print(f"95% CI của uplift (pp): {np.array(ci95)*100}")
print(f"z={z_stat:.3f}; p hai phía={p_value_two_sided:.4f}")
print(f"Ngưỡng hòa vốn: {break_even_lift*100:.2f} pp")
print(f"Lợi ích ròng theo ước lượng điểm: {estimated_net:,.0f} VND")
print(f"SRM scenario: chi²={srm_chi2:.2f}; p={srm_p:.8f}")
```

### 11.1. Cách tránh sử dụng sai mã

- Công thức cỡ mẫu chỉ là **xấp xỉ lập kế hoạch** cho hai tỷ lệ độc lập, phân bổ 1:1; không áp như định lý cho mọi tình huống.
- `ci95` là **khoảng Wald không gộp**, còn p-value dùng **phương sai gộp dưới H0**. Khác nhau ở cách tính SE là điều có chủ đích; đừng trộn lẫn để diễn giải chúng là một phương pháp CI đảo kiểm định hoàn toàn chính xác.
- Mã chỉ dùng **hai dòng số đếm đã chốt**, không có log thật để kiểm tra randomization, missing hoặc exposure. Những bước đó phải được bổ sung khi làm trên dữ liệu sản phẩm.
- **SRM scenario** là dữ liệu mô phỏng lỗi **khác** với bảng kết quả 4.000/4.000. Không cộng hoặc dùng nó để sửa bảng kết quả.
- Không chạy kiểm định lặp đi lặp lại theo từng ngày rồi chỉ giữ ngày p nhỏ nhất, trừ khi đã sử dụng thiết kế tuần tự đúng quy tắc.

## 12. R: đối chiếu phép tính trên cùng bộ số liệu

Trong `base R` có thể đối chiếu số học, p-value hai tỷ lệ và mẫu số:

```r
p_a <- 0.10
p_b <- 0.12
delta <- p_b - p_a
alpha <- 0.05
power <- 0.80
p_bar <- (p_a + p_b) / 2

z_alpha <- qnorm(1 - alpha/2)
z_power <- qnorm(power)
n_approx <- (
  z_alpha * sqrt(2*p_bar*(1-p_bar)) +
  z_power * sqrt(p_a*(1-p_a) + p_b*(1-p_b))
)^2 / delta^2
stopifnot(n_approx > 3840, n_approx < 3842)

n_a <- 4000
n_b <- 4000
x_a <- 400
x_b <- 480
rate_a <- x_a / n_a
rate_b <- x_b / n_b
lift <- rate_b - rate_a

se <- sqrt(
  rate_a*(1-rate_a)/n_a +
  rate_b*(1-rate_b)/n_b
)
ci <- lift + c(-1, 1) * z_alpha * se

p_pool <- (x_a + x_b)/(n_a + n_b)
se_h0 <- sqrt(p_pool*(1-p_pool)*(1/n_a + 1/n_b))
z <- lift / se_h0
p_two <- 2 * pnorm(-abs(z))

stopifnot(
  abs(lift - 0.02) < 1e-12,
  ci[1] > 0.0062,
  ci[2] < 0.0338,
  z > 2.85, z < 2.87,
  p_two > 0.0042, p_two < 0.0044
)

# prop.test mặc định có hiệu chỉnh continuity; đặt correct=FALSE
# để đối chiếu kiểm định hai tỷ lệ dạng score/z ở đây.
test <- prop.test(
  x = c(x_b, x_a),
  n = c(n_b, n_a),
  alternative = "two.sided",
  correct = FALSE
)
stopifnot(abs(unname(test$p.value) - p_two) < 1e-8)

cat("Cỡ mẫu xấp xỉ mỗi arm:", n_approx, "\n")
cat("Uplift pp:", 100*lift, "\n")
cat("CI Wald pp:", 100*ci, "\n")
cat("p hai phía:", p_two, "\n")
```

**Phân biệt:** `prop.test()` trả một **khoảng tin cậy theo phương pháp riêng của hàm**, không nhất thiết trùng `ci` Wald tự tính ở đây. Khi báo kết quả, phải ghi rõ phương pháp khoảng và kiểm định, không chọn công thức dựa trên khoảng nào đẹp hơn.

## 13. Mẫu kế hoạch thử nghiệm để chốt trước khi thu thập

Đoạn dưới là **mẫu mô tả**, không phải bằng chứng có thử nghiệm thật nào đã được đăng ký:

```text
Tên: A/B trình bày tổng chi phí và nút thanh toán.
Phiên bản kế hoạch: v1, đóng trước khi xem outcome chính.

Câu hỏi:
  Việc phân bổ giao diện B thay A có làm đổi tỷ lệ
  hoàn tất mua trong 7 ngày ở người đủ điều kiện không?

Đơn vị phân bổ/phân tích:
  user_id; một người vào kỳ thử một lần, gán arm ổn định.

Điều kiện tham gia:
  Bắt đầu luồng thanh toán lần đầu trong kỳ,
  đủ định danh ổn định, không bị thử nghiệm xung đột.

Arm:
  A = hiện hành.
  B = đổi cách hiển thị tổng chi phí và nút hoàn tất.
  Các điều kiện còn lại giữ nguyên theo kế hoạch.

Randomization:
  50/50, randomizer theo user_id, không đổi sau assignment.

KPI chính:
  1 nếu có ≥1 đơn hoàn tất hợp lệ trong [eligible_at,
  eligible_at + 7 ngày), ngược lại 0 khi follow-up đủ.

Estimand:
  ITT chênh xác suất chuyển đổi p_B - p_A.

Giả thuyết:
  H0: p_B - p_A = 0;
  H1: p_B - p_A != 0 (hai phía).

α và power:
  α = 0,05 hai phía; power mục tiêu = 80% tại uplift +2 pp.
  Baseline dự kiến A = 10%.

Cỡ mẫu:
  ≥4.000 người có follow-up đầy đủ mỗi arm, 8.000 tổng.
  Nếu ước tính thiếu 10%, lên kế hoạch tuyển thêm nhưng
  không coi thiếu có chọn lọc là được giải quyết.

Đo lường:
  Đủ 7 ngày cho người cuối, có thời gian chốt sự kiện đến muộn.
  Giữ một người một nhãn và một arm; ghi dữ liệu missing.

SRM và guardrails:
  Kiểm tra phân bổ/định danh/SRM theo thiết kế.
  Giám sát lỗi thanh toán, hoàn tiền, độ trễ, khiếu nại;
  ngưỡng bảo vệ/rollback được định nghĩa trước.

Phân tích:
  Chênh lệch tỷ lệ theo assignment, SE/CI và p theo phương
  pháp đã chốt; phân tích phân khúc là thứ cấp/khám phá,
  kiểm soát nhiều kiểm định nếu cần.

Dừng/đọc kết quả:
  Không quyết định hiệu quả dựa trên p-value nhìn liên tục;
  chỉ đọc chính khi mẫu và outcome đã hoàn tất, trừ khi
  dùng thiết kế tuần tự đăng ký trước.

Quyết định:
  Xem hiệu ứng, CI, mức hòa vốn, an toàn, SRM, missing,
  tác động theo nhóm và khả năng vận hành trước rollout.
```

**Chốt kế hoạch không có nghĩa mọi giả định chắc chắn đúng.** Nó giúp phân biệt sai khác phát sinh do dữ liệu với việc **đổi luật chơi** sau khi nhìn kết quả. Mọi sửa đổi phải có phiên bản, thời điểm và lý do.

## 14. Rủi ro thường gặp khi đi từ giả thuyết sang thực thi

| Sai sót | Vì sao gây vấn đề | Cách phòng tránh |
|:--|:--|:--|
| Chỉ nói “tăng doanh thu” mà không chốt KPI | Mẫu số và mục tiêu đổi sau khi nhìn kết quả. | Một primary metric, định nghĩa tử số/mẫu số trước chạy. |
| Ngẫu nhiên theo phiên nhưng phân tích theo người | Cùng người có thể thấy A và B, sai đơn vị độc lập. | Ngẫu nhiên hóa theo `user_id` ổn định. |
| Chỉ đo người đã tải B thành công | Lọc sau phân bổ có thể làm mất ITT. | Phân tích theo assignment và ghi riêng exposure. |
| Lọc người không mua vì cho rằng “chưa tương tác đủ” | Có thể loại đúng những người bị B làm bỏ dở. | Chốt eligibility **trước can thiệp**, không điều kiện hóa outcome. |
| Chọn baseline 10% nhưng thực tế 1% | Cỡ mẫu tính trước có thể thiếu power. | Phân tích độ nhạy baseline và sự kiện hiếm trước chạy. |
| Ngừng lúc thấy p<0,05 sau nhiều lần nhìn | Tăng nguy cơ dương tính giả so với kế hoạch cố định. | Dừng cố định hoặc phương pháp tuần tự hợp lệ. |
| KPI B tăng nhưng event A mất do hệ thống | Uplift có thể là lỗi tracking. | Đối chiếu nguồn server, missing theo arm và A/A. |
| Đổi 50/50 thành 90/10 mà không tính lại n | Sai power và SE. | Tính theo phân bổ thực và quy tắc randomizer. |
| Nhiều khách bị phân ngẫu nhiên theo cùng cửa hàng | Tương quan nội cụm khiến SE quá lạc quan. | Xác định cụm độc lập và thiết kế/SE theo cụm. |
| Nhìn A/B ở mỗi vùng rồi chỉ quảng bá vùng thắng | Nhiều kiểm định, selection và giảm tính tái lập. | Ghi phân tích thứ cấp, CIs và kế hoạch xác nhận. |
| Coi p>0,05 của guardrail là “an toàn” | Không bác bỏ không chứng minh không có tác hại. | Biên an toàn, power và giám sát phù hợp. |
| Thay đổi giá, ưu đãi, UI cùng lúc | Không biết thành phần nào tạo hiệu ứng. | Một can thiệp rõ nghĩa hoặc factorial design có chủ đích. |
| Dùng doanh thu gộp thay biên đóng góp tăng thêm | Đánh giá ROI quá lạc quan. | Mô hình hóa margin, hoàn tiền, chi phí triển khai. |
| Mở rộng 100% rồi kỳ vọng hiệu ứng y hệt | Dân số/công suất thay đổi và có hiệu ứng tương tác. | Rollout theo giai đoạn, kiểm tra external validity và drift. |

## 15. Quy trình làm việc từ bản đề xuất tới quyết định cuối

1. **Business framing:** viết một câu dự đoán có hành động và hậu quả, ví dụ “B làm tăng số người hoàn tất mua đủ để bù chi phí và không làm tăng lỗi thanh toán”.
2. **Causal estimand:** xác định tác động của **phân bổ B/A** lên **chuyển đổi 7 ngày** trong người đủ điều kiện.
3. **Eligibility & randomization:** người dùng nào được random, cách gán ổn định, có phân tầng hoặc cụm không?
4. **Metric contract:** công thức chuyển đổi, mẫu số và xử lý trùng/đến muộn/không hoàn tất.
5. **MDE, power & sample:** tính từ baseline có căn cứ, mức hiệu ứng tối thiểu đáng quan tâm, α, power và phân bổ.
6. **Guardrails & monitoring:** thiết kế rollback, SRM, logging và cách xử lý lỗi vận hành khác phép kiểm định hiệu quả.
7. **Pre-analysis plan:** chốt phương pháp kiểm định/CI, nhiều KPI, thời điểm dừng, phân tích phụ và quyết định.
8. **Chạy và đối soát:** so arm assignment với exposure và outcome, giữ lịch sử lỗi và lý do thiếu dữ liệu.
9. **Phân tích:** ước lượng uplift, CI, p-value theo thiết kế, cân nhắc lợi ích kinh doanh và yếu tố ngoại cảnh.
10. **Quyết định và học hỏi:** giữ A, thử lại B, mở rộng dần hoặc nghiên cứu tiếp theo; ghi rõ điều biết được và điều chưa thể khẳng định.

**Một A/B test có kết quả “không có ý nghĩa” vẫn có thể có giá trị** nếu nó loại trừ được những mức hiệu ứng đủ lớn trong khoảng tin cậy hợp lệ, phát hiện lỗi đo lường hoặc giúp hiệu chỉnh giả định về cỡ mẫu và rủi ro. Không nên dùng p-value duy nhất để gọi thử nghiệm “thất bại”.

## 16. Bài tập tự kiểm tra

**Tình huống độc lập với ví dụ chính:** một nhóm thử màn hình đăng ký B thay cho A. Họ ngẫu nhiên hóa **theo người dùng** với tỷ lệ 50/50; mỗi người được theo dõi đủ bảy ngày, có đúng một nhãn `registered=1/0`. Đây là **dữ liệu giả định khác**, không gộp với bộ 8.000 người ở mục 9.

| Arm | Người dùng | Đăng ký | Không đăng ký |
|:--|--:|--:|--:|
| A | **2.000** | **400** | **1.600** |
| B | **2.000** | **480** | **1.520** |

Nhóm đã chốt trước rằng KPI chính là tỷ lệ đăng ký 7 ngày, kiểm định **hai phía `\alpha=0,05`**. Khi mở rộng, dự kiến có **50.000 người/tháng**; biên đóng góp tăng thêm là **80.000 VND/mỗi đăng ký tăng thêm**, chi phí tăng thêm của B **1.600 VND trên mỗi người**. Giả sử các chi phí/khối lượng này cố định trong bài tính.

**Yêu cầu (tự làm trước khi xem đáp án):**

1. Tính tỷ lệ A/B, uplift **điểm phần trăm** và uplift **tương đối**. Có bao nhiêu đăng ký nhiều hơn B trong hai arm đồng cỡ mẫu?
2. Tính tỷ lệ gộp `\hat p_{\mathrm{pool}}` dưới `H_0` và `SE_{H_0}`; từ đó tính z và p-value **hai phía**. Có bác bỏ `H_0` ở 5% không?
3. Tính `SE` **không gộp** của uplift và **CI Wald hai phía 95%**, cho biết khoảng trên thang **điểm phần trăm**.
4. Tính ngưỡng uplift **hòa vốn** theo công thức `\delta_{\mathrm{BE}}=C/M`. Uplift quan sát vượt ngưỡng đó không? CI hai phía có hoàn toàn nằm trên ngưỡng không?
5. Tính lợi ích ròng theo ước lượng điểm nếu hiệu ứng có thể chuyển sang 50.000 người.
6. Nếu arm B có 2.000 người **được phân bổ** nhưng 150 người không thấy B do lỗi client, có nên loại 150 người khỏi KPI chính ITT hay không? Cần kiểm tra những gì?
7. Nếu KPI guardrail **tỷ lệ lỗi** có `p=0,20`, có thể kết luận B an toàn tuyệt đối không? Nên làm gì?

### Đáp án tự đối chiếu

**1. Tỷ lệ và uplift:**

```text
A = 400/2.000 = 20,00%.
B = 480/2.000 = 24,00%.
Uplift tuyệt đối = 24% − 20% = +4 pp.
Uplift tương đối = (24%−20%)/20% = +20%.
Chênh số đăng ký ở hai nhóm bằng cỡ = 480−400 = +80.
```

**2. Kiểm định hai phía ở `\alpha=5\%`:**

```text
p_pool = (400+480)/(2.000+2.000) = 880/4.000 = 0,22.
SE_H0 = sqrt(0,22×0,78×(1/2.000+1/2.000))
      = sqrt(0,0001716) ≈ 0,01310.
z = (0,24−0,20)/0,01310 ≈ 3,054.
p hai phía ≈ 0,0023.
```

Do p-value xấp xỉ `0,0023<0,05`, **bác bỏ `H_0:\Delta=0`** theo mô hình và phương pháp kiểm định đã chốt.

**3. Khoảng tin cậy:**

```text
SE không gộp = sqrt(0,20×0,80/2.000 + 0,24×0,76/2.000)
             = sqrt(0,0001712) ≈ 0,01308.

95% CI Wald = 0,04 ± 1,96×0,01308
            ≈ [0,01435; 0,06565]
            ≈ [+1,44; +6,56] pp.
```

Khoảng hai phía **chưa nói chắc mức tăng đúng bằng 4 pp**; nó mô tả bất định của ước lượng điểm theo mô hình.

**4. Ngưỡng hòa vốn:**

```text
δ_BE = 1.600 / 80.000 = 0,02 = +2 pp.
Điểm uplift quan sát +4 pp > ngưỡng +2 pp.
Nhưng cận dưới CI 95% chỉ +1,44 pp < +2 pp.
```

Do đó mức tăng quan sát **vượt** ngưỡng kinh doanh, nhưng khoảng hai phía 95% vẫn chứa các hiệu ứng **chưa đủ hòa vốn**. Nếu yêu cầu xác nhận tác động **lớn hơn 2 pp**, cần kế hoạch kiểm định với **biên thắng** và độ tin cậy tương ứng, không dùng p-value đối với mốc 0 để trả lời thay.

**5. Lợi ích ròng dựa trên ước lượng điểm:**

```text
Đăng ký tăng thêm kỳ vọng = 50.000 × 0,04 = 2.000.
Biên đóng góp tăng thêm = 2.000 × 80.000 = 160 triệu VND.
Chi phí tăng thêm = 50.000 × 1.600 = 80 triệu VND.
Lợi ích ròng theo ước lượng điểm ≈ +80 triệu VND/tháng.
```

Đây là **kịch bản kỳ vọng có điều kiện**, không phải lợi nhuận đã ghi nhận.

**6. Lỗi hiển thị và ITT:** **không tự loại** 150 người được gán B khỏi KPI chính dựa trên việc họ không thấy B. Giữ nhóm theo **assignment**, điều tra nguyên nhân render thất bại, đo outcome đủ, báo tỷ lệ noncompliance/exposure theo arm và cân nhắc mô hình phù hợp nếu muốn nghiên cứu tác động của việc thực sự thấy B.

**7. Guardrail:** `p=0,20` chỉ có nghĩa chưa đủ bằng chứng để bác bỏ `H_0` theo phép kiểm định ấy; **không chứng minh** B không gây tác hại. Kiểm tra chênh lệch lỗi, khoảng tin cậy, số sự kiện, biên xấu đi chấp nhận được, cỡ mẫu/power và quy tắc giám sát an toàn trước khi mở rộng.

### Mã ngắn tự đối chiếu bài tập

```python
from math import sqrt
from scipy.stats import norm

n_a, x_a = 2000, 400
n_b, x_b = 2000, 480
p_a, p_b = x_a/n_a, x_b/n_b
delta = p_b - p_a

p_pool = (x_a+x_b)/(n_a+n_b)
se_h0 = sqrt(p_pool*(1-p_pool)*(1/n_a+1/n_b))
z = delta/se_h0
p_two = 2*norm.sf(abs(z))
se = sqrt(p_a*(1-p_a)/n_a+p_b*(1-p_b)/n_b)
ci = (delta-1.96*se, delta+1.96*se)

break_even_delta = 1600/80000
expected_net = 50000*(delta*80000-1600)
assert abs(delta-0.04) < 1e-12
assert 0.0022 < p_two < 0.0024
assert 0.0143 < ci[0] < 0.0145
assert 0.0655 < ci[1] < 0.0658
assert break_even_delta == 0.02
assert expected_net == 80_000_000
print("z, p, CI, break-even, net:", z, p_two, ci,
      break_even_delta, expected_net)
```

## 17. Checklist trước khi cho phép triển khai A/B test

- [ ] Đã biến mục tiêu kinh doanh thành **câu hỏi nhân quả và estimand** rõ ràng.
- [ ] Đã chốt **đối tượng đủ điều kiện, đơn vị phân bổ, cơ chế randomization và gán ổn định**.
- [ ] Đã mô tả **khác biệt duy nhất giữa A/B**, tránh can thiệp lẫn và thử nghiệm xung đột.
- [ ] Đã xác định **KPI chính, công thức, mẫu số, cửa sổ kết quả và điều kiện chốt dữ liệu**.
- [ ] Đã chọn **mức ý nghĩa, phía kiểm định, power, baseline và MDE** trước khi xem outcome.
- [ ] Đã tính **cỡ mẫu cho phân bổ thực tế**, xét người bị mất theo dõi và khả năng phân cụm.
- [ ] Đã chuẩn bị **log assignment, exposure, outcome, khóa người dùng và sự kiện đủ điều kiện** để đối soát.
- [ ] Đã có kế hoạch **SRM, A/A, chất lượng tracking, missing và lỗi phân bổ**.
- [ ] Đã định nghĩa **guardrail/rollback** với tiêu chuẩn chứ không chỉ nhìn p-value.
- [ ] Đã chốt **thời gian tuyển, chờ đủ theo dõi, thời điểm dừng và quy tắc nhiều lần xem dữ liệu**.
- [ ] Đã lập kế hoạch báo **ước lượng điểm, CI, p-value, lợi ích kinh doanh và rủi ro** cùng nhau.
- [ ] Đã xác định **khi nào không nên suy rộng** thử nghiệm sang người dùng, khu vực hoặc điều kiện vận hành khác.
- [ ] Đã lưu **kế hoạch tiền phân tích, snapshot, seed/cơ chế phân bổ, phiên bản giao diện và mã** để tái lập.

**Ghi nhớ:** Một A/B test tốt bắt đầu **trước khi có p-value**. Người phân tích phải chuyển giả thuyết “B tốt hơn A” thành **can thiệp rõ nghĩa, đối tượng và đơn vị ngẫu nhiên hóa đúng, KPI có mẫu số kiểm toán được, MDE/cỡ mẫu có căn cứ, quy tắc kiểm định và guardrail chốt trước**. Kết quả chỉ hữu ích cho DATA_ANALYTICS khi dữ liệu đáng tin, tác động và bất định được trình bày đúng thiết kế, và quyết định cuối xét cả **ý nghĩa thống kê, giá trị kinh doanh và rủi ro triển khai**.
