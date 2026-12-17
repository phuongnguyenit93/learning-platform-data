# Small multiples để so sánh nhiều nhóm nhất quán

> **Thông điệp chính:** *Small multiples* (các biểu đồ nhỏ lặp lại, còn gọi là *faceting/trellis plots*) đặt **cùng một loại biểu đồ** trong nhiều ô, mỗi ô cho một nhóm hoặc một lát cắt dữ liệu. Giá trị của kỹ thuật này không chỉ là “chia một biểu đồ lớn thành nhiều biểu đồ nhỏ”, mà là tạo **ngữ pháp trực quan nhất quán**: cùng định nghĩa chỉ số, cùng đơn vị, thang trục có thể so sánh, cách biểu diễn màu và thời gian ổn định. Nhờ vậy, người xem đối chiếu được **mức độ**, **xu hướng**, **điểm bất thường** và **khác biệt giữa nhóm** mà không phải giải mã lại biểu đồ ở mỗi ô.

Bài thuộc chương **Trực quan hóa dữ liệu** của module **DATA_ANALYTICS**. Trong công việc phân tích dữ liệu, ta chuyển câu hỏi kinh doanh thành kế hoạch, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Ở đây, mục tiêu không chỉ vẽ “cho đẹp” mà là thiết kế phép so sánh **đúng về số liệu**, **nhất quán về hình thức** và **hữu ích cho quyết định kinh doanh**.

**Sau khi học, bạn có thể:**

1. Nhận diện khi nào dùng small multiples thay cho một biểu đồ chồng quá nhiều đường hoặc một bảng tổng hợp.
2. Định nghĩa rõ **grain**, nhóm, trục chung, mẫu số, đơn vị, mốc thời gian và tập dữ liệu dùng trong mọi ô.
3. Thiết kế biểu đồ **line, bar, dot plot, histogram, scatterplot và heatmap** theo dạng nhiều ô mà không đánh tráo thang đo.
4. Tính và trực quan hóa một bộ dữ liệu giả định **4 thị trường × 4 tuần**, đối soát chỉ số theo từng nhóm và chỉ số gộp có trọng số.
5. Tránh lỗi **free y-scale**, màu đổi nghĩa, bin khác nhau, trục thời gian lệch, missing biến thành zero và nhóm nhỏ bị so như nhóm lớn.
6. Phân biệt so sánh mô tả với khẳng định **nhân quả**, và biết khi nào cần thể hiện khoảng bất định/nguồn dữ liệu.
7. Viết mã **Python/pandas/Matplotlib** và **R/ggplot2** có kiểm tra số học, cùng checklist nghiệm thu dashboard.

**Tất cả số liệu và thị trường trong bài đều là dữ liệu giả định nhằm học cách trực quan hóa, không đại diện cho hoạt động của một doanh nghiệp cụ thể.**

## 1. Từ câu hỏi kinh doanh tới cấu trúc nhiều ô

Giả sử đội vận hành một nền tảng cho thuê hỏi:

> “Trong bốn tuần gần đây, tỷ lệ người dùng đủ điều kiện hoàn tất ít nhất một đặt chỗ ở các thị trường khác nhau biến động như thế nào? Thị trường nào tăng, giảm, và diễn biến chung có che lấp vấn đề riêng của thị trường nào không?”

Có ba cách trình bày thường gặp:

| Cách trình bày | Ưu điểm | Nhược điểm |
|---|---|---|
| **Một biểu đồ đường chung, bốn đường** | Gọn; dễ nhìn khoảng cách trực tiếp nếu đường không chồng nhau. | Dễ rối với nhiều nhóm, nhiều màu/chú giải; khó đọc đường chồng lấn. |
| **Bảng 4×4 số tỷ lệ** | Dễ đối soát giá trị chính xác. | Khó nhận ra ngay nhịp thay đổi hoặc đường tăng/giảm. |
| **Small multiples, mỗi thị trường một ô** | Mỗi nhóm có “không gian riêng”, các dạng xu hướng rõ, dễ lặp lại. | Chiếm diện tích; **dễ gây hiểu sai nếu mỗi ô đổi trục hay cách tính**. |

Small multiples đặc biệt hữu ích khi:

- Có **nhiều nhóm có cấu trúc dữ liệu tương tự**: thị trường, khu vực, loại khách, cohort, kênh tiếp cận hoặc phân khúc.
- Muốn trả lời **cùng một câu hỏi** cho từng nhóm: tăng/giảm thế nào, khác biệt ra sao, có điểm bất thường nào?
- Các chuỗi quá nhiều hoặc giao nhau khiến một biểu đồ chung khó đọc.
- Có đủ diện tích để đặt các ô với kích thước hợp lý, cùng chú giải và một trật tự được chọn rõ.

**Không bắt buộc dùng small multiples** nếu chỉ có hai đường rất dễ đọc, nếu nhóm quá nhiều khiến mỗi ô thành chấm li ti, hoặc khi các nhóm **không có mẫu số/đơn vị so sánh được**. Khi đó có thể dùng dot plot xếp hạng, heatmap, bảng kèm sparkline hoặc bộ lọc tương tác.

### 1.1. Một quyết định trực quan vẫn là một quyết định phân tích

Trước khi chọn hình vẽ, hãy chốt:

1. **Câu hỏi:** so mức tuyệt đối giữa thị trường, so tốc độ thay đổi, hay tìm đột biến?
2. **Chỉ số:** tỷ lệ chuyển đổi theo user, số booking, hay doanh thu?
3. **Grain:** một dòng thị trường–tuần hay một người–tuần?
4. **Nhóm:** thị trường nào thuộc quần thể cần so?
5. **Thời gian:** cùng mốc tuần, múi giờ và cửa sổ outcome?
6. **Mẫu số:** ai được tính là đủ điều kiện và có đủ thời gian quan sát?
7. **Hàm ý:** quyết định nào thay đổi khi một ô có xu hướng khác biệt?

Biểu đồ chỉ đáng tin khi **mỗi ô trả lời cùng một định nghĩa câu hỏi**, ngoài biến dùng để chia nhóm.

## 2. “Ngữ pháp” của small multiples: thứ gì phải nhất quán?

Hãy tưởng tượng một ma trận gồm bốn ô. Mỗi ô có thể dùng một tiêu đề thị trường khác nhau, nhưng mọi yếu tố còn lại nên **giữ cùng ý nghĩa**.

| Thành phần | Quy tắc mặc định khi so sánh giữa nhóm | Nếu khác nhau, phải làm gì? |
|---|---|---|
| **Loại biểu đồ** | Đều là line, đều là bar, hoặc đều là một hình khác phù hợp. | Không trộn line với area/bar chỉ vì một nhóm nhìn đẹp hơn. |
| **Trục x** | Cùng biến thời gian/danh mục, cùng thứ tự và miền. | Nếu nhóm có kỳ thiếu, biểu diễn **missing** rõ; không tự co trục x cho nhóm ấy. |
| **Trục y** | Cùng đơn vị, cùng giới hạn khi so mức độ. | Nếu dùng `free_y` vì muốn nhìn hình dạng, phải **ghi rõ không so độ cao trực tiếp**. |
| **Mẫu số/KPI** | Cùng công thức, grain và cửa sổ đo. | Không đặt “bookings/user” cạnh “bookings/session” dưới chung nhãn “conversion”. |
| **Màu sắc** | Cùng màu mang cùng một ý nghĩa trong mọi ô. | Nếu màu encode trạng thái khác, dùng legend nhất quán và giải thích rõ. |
| **Vị trí mốc tham chiếu** | Một ngưỡng `target` hay baseline có cùng ý nghĩa. | Nếu mỗi thị trường có target riêng, phải ghi con số và mục đích khác biệt. |
| **Thứ tự ô** | Cố định theo kinh doanh, địa lý, quy mô hoặc một thước đo đã nói rõ. | Nếu xếp theo hiệu ứng, ghi “xếp theo …” và **không đổi thứ tự tùy tiện mỗi tuần**. |
| **Nhãn và chú giải** | Tên nhóm, đơn vị, tên KPI, kỳ theo dõi rõ. | Không để người xem phải nhớ màu khi chuyển từ ô này sang ô khác. |
| **Khoảng bất định** | Cùng cách tính CI/SE và mức bao phủ khi có. | Không dùng 95% CI ở ô này, 80% CI ở ô khác mà không nêu. |
| **Nguồn và phiên bản** | Cùng snapshot/logic xử lý số liệu. | Ghi version và lý do nếu số liệu một nhóm được hiệu chỉnh khác. |

**Tư duy cốt lõi:** Small multiples thành công khi **khác biệt nhìn thấy trên biểu đồ đến từ dữ liệu**, không phải từ cách trang trí hoặc mức phóng đại tùy ô.

## 3. Bộ dữ liệu chính: bốn thị trường qua bốn tuần

Chúng ta tạo một bảng tổng hợp **16 dòng = 4 thị trường × 4 tuần**, với các trường:

- `market`: HCM, HN, DN, CT — các mã thị trường giả định.
- `week`: W1, W2, W3, W4 — bốn tuần liên tiếp trong dữ liệu học tập, không phải ngày lịch thật.
- `eligible_users`: số **người dùng duy nhất trong thị trường và tuần đó** đủ điều kiện vào luồng đặt chỗ.
- `converted_users`: số trong nhóm đủ điều kiện có **ít nhất một booking hợp lệ** trong cửa sổ theo dõi của tuần, mỗi người đếm nhiều nhất **một lần trong market-week**.
- `conversion_rate`: `converted_users / eligible_users`; để vẽ có thể nhân 100 thành `conversion_pct`.

Đối với ví dụ này, giả định mỗi tuần đã kết thúc và **outcome đủ kỳ**, hai bảng eligibility/conversion được đối soát trọn vẹn, người dùng thuộc **một thị trường trong mỗi tuần**. Một người có thể trở lại ở **tuần khác**, nên khi gộp các tuần, `eligible_users` biểu diễn **lượt người–tuần**, **không** tự là số người duy nhất trong toàn bốn tuần.

### 3.1. Bảng nguồn đã tổng hợp

| Thị trường | Tuần | Eligible users | Converted users | Conversion rate |
|---|---|---:|---:|---:|
| **HCM** | W1 | 1.000 | 200 | **20%** |
| HCM | W2 | 1.000 | 220 | **22%** |
| HCM | W3 | 1.000 | 240 | **24%** |
| HCM | W4 | 1.000 | 260 | **26%** |
| **HN** | W1 | 600 | 120 | **20%** |
| HN | W2 | 600 | 126 | **21%** |
| HN | W3 | 600 | 132 | **22%** |
| HN | W4 | 600 | 138 | **23%** |
| **DN** | W1 | 400 | 100 | **25%** |
| DN | W2 | 400 | 96 | **24%** |
| DN | W3 | 400 | 92 | **23%** |
| DN | W4 | 400 | 88 | **22%** |
| **CT** | W1 | 200 | 30 | **15%** |
| CT | W2 | 200 | 34 | **17%** |
| CT | W3 | 200 | 38 | **19%** |
| CT | W4 | 200 | 42 | **21%** |

**Định nghĩa thống kê mô tả:**

\[
r_{m,w}=
\frac{\operatorname{converted\_users}_{m,w}}
{\operatorname{eligible\_users}_{m,w}},
\qquad
r_{m,w}^{(\%)}=100r_{m,w}.
\]

Trong mỗi ô, **mỗi điểm** là **một thị trường–tuần** và mỗi đường nối các tuần của cùng thị trường theo thứ tự W1→W4. Không dùng `COUNT(booking_id)` làm tử số nếu KPI là **người dùng chuyển đổi**: một người có ba booking vẫn chỉ tính là một người converted trong tuần đó.

### 3.2. Các phép đối soát bắt buộc

- Mỗi cặp `(market,week)` có **đúng một dòng**.
- `0\leq converted\_users\leq eligible\_users`.
- `eligible_users>0` trước phép chia; nếu bằng 0 thì tỷ lệ **không xác định**, không phải 0%.
- Tỷ lệ được tính từ **tử số/mẫu số**, không lấy trung bình các tỷ lệ thuộc các tập con bất kỳ nếu chưa xét trọng số.
- Cùng chuẩn thời gian, định nghĩa eligible, booking hợp lệ và độ trễ dữ liệu giữa các thị trường.
- Bốn tuần W1–W4 phải **đủ kỳ theo dõi**, không lẫn tuần đang còn ghi nhận booking.

Đối soát trước vẽ quan trọng vì lỗi số liệu có thể tạo ra một “xu hướng” bắt mắt nhưng không thực.

## 4. Đọc đúng small multiples từ dữ liệu trên

Cách bố trí phù hợp là **2 hàng × 2 cột**: hàng trên gồm **HCM, HN**, hàng dưới gồm **DN, CT**. Mỗi ô có đường W1–W4, cùng trục y **0–30%**, tên thị trường và nhãn điểm cuối. Bảng dưới tóm tắt giá trị cần xuất hiện trong bốn ô; biểu đồ thực tế có thể dựng bằng mã Python/R ở các mục sau.

| Ô biểu đồ | W1 → W4 | Thay đổi tuyệt đối | Hình dạng |
|---|---|---:|---|
| HCM | 20% → 26% | **+6 điểm phần trăm** | Tăng đều, 2 điểm phần trăm/tuần. |
| HN | 20% → 23% | **+3 điểm phần trăm** | Tăng đều, 1 điểm phần trăm/tuần. |
| DN | 25% → 22% | **−3 điểm phần trăm** | Giảm đều, 1 điểm phần trăm/tuần. |
| CT | 15% → 21% | **+6 điểm phần trăm** | Tăng đều, 2 điểm phần trăm/tuần. |

**Câu chuyện mà small multiples giúp nhận ra:** Ba thị trường tăng (HCM, HN, CT), nhưng **DN giảm từ 25% xuống 22%**. Tỷ lệ gộp toàn hệ thống có thể đang đi lên; nếu chỉ nhìn tổng, nhóm vận hành dễ bỏ qua DN.

**Không kết luận nguyên nhân** từ bốn đường này. Giá, nhu cầu, mùa vụ, chất lượng sản phẩm, quảng cáo hoặc thay đổi thành phần người dùng có thể ảnh hưởng. Small multiples là **trực quan hóa mô tả**, không thay thế một nghiên cứu nhân quả.

## 5. Trục chung: điều kiện quyết định khả năng so sánh

### 5.1. Giữ cùng giới hạn y khi muốn so mức độ

Với tỷ lệ từ 15% đến 26%, có thể dùng:

\[
y\text{-axis}\in[0\%,30\%]
\]

cho **cả bốn ô**; các vạch chia `0,10,20,30\%` giống nhau. Trục x ở cả bốn ô là W1, W2, W3, W4 với cùng khoảng cách.

Điều này cho phép người đọc nhìn:

- DN bắt đầu cao nhất (25%).
- CT bắt đầu thấp nhất (15%).
- HCM kết thúc cao nhất (26%).
- DN có độ dốc âm, trong khi ba thị trường còn lại tăng.
- Biên độ thay đổi HCM và CT đều **6 điểm phần trăm**, HN và DN đều **3 điểm phần trăm về trị tuyệt đối**.

### 5.2. Vì sao `free_y` có thể gây hiểu sai?

Giả sử một thư viện tự chọn `ymin,ymax` riêng cho từng ô theo dữ liệu:

- HCM: 20–26%.
- HN: 20–23%.
- DN: 22–25%.
- CT: 15–21%.

Nếu mỗi ô đều được kéo dài tới gần kín chiều cao, một thay đổi **+3 điểm phần trăm** ở HN có thể trông lớn bằng **+6 điểm phần trăm** ở HCM hoặc CT. Người đọc có thể đánh đồng độ dốc **theo pixel** với độ thay đổi thực.

**Mặc định khi so mức độ:** dùng `fixed scales`, cùng giới hạn trục y.

**Ngoại lệ có chủ đích:** Nếu mục tiêu chỉ là khám phá **hình dạng tương đối** của hàng chục chuỗi có biên độ quá khác nhau, có thể dùng `free_y` hoặc chuẩn hóa mỗi nhóm về chỉ số gốc 100 — nhưng phải ghi rõ **không được so chiều cao/độ dốc trên cùng đơn vị tuyệt đối giữa các ô**. Nếu quyết định phụ thuộc mức tuyệt đối, nên có thêm biểu đồ chung hoặc bảng giá trị.

### 5.3. Khi nào trục y bắt đầu từ 0?

- **Biểu đồ cột (bar):** về nguyên tắc nên bắt đầu tại **0**, vì chiều dài cột mã hóa giá trị bằng độ dài. Cắt trục khiến sự khác biệt trông phóng đại.
- **Biểu đồ đường (line):** không nhất thiết bắt đầu tại 0 trong mọi trường hợp, vì vị trí và xu hướng mang thông tin chính. Nhưng nếu muốn **so mức độ tuyệt đối giữa các ô**, phải giữ **cùng một miền y**, ghi rõ nếu cắt trục và cân nhắc ảnh hưởng đến cảm nhận độ dốc.
- **Biểu đồ phân phối:** cùng miền trục, cùng bin hoặc cùng bandwidth theo mục tiêu; với density, chiều cao không đại diện trực tiếp số người.
- **Heatmap:** cùng miền giá trị–màu (*color scale*), tránh mỗi ô tự co min/max.

Đối với ví dụ chính, miền `0–30\%` là lựa chọn đơn giản, dễ đối chiếu và chứa đủ mọi điểm.

### 5.4. Cùng thang đo nhưng không cùng đơn vị thì vẫn sai

Không đặt doanh thu **triệu VND** ở ô HCM và **nghìn VND** ở ô HN dưới chung nhãn “Revenue”, dù cả hai cùng có trục 0–100. Trước khi vẽ, chuẩn hóa:

- Đơn vị tiền tệ, tỷ giá (nếu có), thuế/hoàn tiền;
- % so với điểm phần trăm;
- người dùng, phiên hay booking;
- ngày lịch theo múi giờ, tuần ISO hay cohort kể từ mốc vào thí nghiệm.

**Tính nhất quán số học quan trọng hơn cấu hình `sharey=True`.**

## 6. Chọn bố cục, thứ tự nhóm và điểm tham chiếu

### 6.1. Ô nào đứng trước?

Có nhiều thứ tự hợp lý:

1. **Theo thứ tự nghiệp vụ cố định:** HCM, HN, DN, CT. Dễ so các dashboard theo thời gian.
2. **Theo khu vực địa lý:** nếu có nhóm vùng rõ ràng.
3. **Theo quy mô người dùng:** giúp ưu tiên diễn giải các nhóm ảnh hưởng nhiều đến tỷ lệ gộp.
4. **Theo giá trị KPI ở mốc cuối:** giúp nhận diện mức cao–thấp, nhưng thứ tự có thể thay đổi theo thời gian.
5. **Theo mức thay đổi W4−W1:** tốt khi câu hỏi chính là ai tiến bộ/đi xuống.

Nếu sắp xếp **theo KPI**, hãy ghi rõ: “Ô xếp theo tỷ lệ W4 giảm dần”. Đừng thay thứ tự mà không chú thích; vị trí ô là tín hiệu chú ý mạnh.

Trong bài này, dùng **thứ tự cố định HCM → HN → DN → CT** ở cả Python/R. Người đọc có thể đối chiếu bảng với bốn ô không phải dò lại.

### 6.2. Một trục chung không tự đủ nếu các ô thiếu nhãn

Mỗi ô nên có:

- **Tên nhóm** rõ và ngắn.
- **Tên chỉ số và đơn vị**, nếu tiêu đề chung chưa đủ.
- **Mốc thời gian** (W1–W4) không bị che.
- **Giá trị điểm cuối** (ví dụ 26%) hoặc nhãn thay đổi (ví dụ +6 điểm phần trăm).
- Khi có ít người dùng, **mẫu số n** hoặc đường dẫn tới bảng n.
- Ghi chú **không phải suy luận nhân quả** nếu biểu đồ dễ bị hiểu thành tác động của một thay đổi.

Tránh gắn nhãn lên **mọi điểm** trong hàng chục ô: dữ liệu nhỏ vẫn có thể thành rối chữ. Chọn điểm đầu/cuối, ngưỡng hoặc điểm bất thường có ý nghĩa.

### 6.3. Đường mục tiêu chung

Giả sử ngưỡng vận hành được chốt là **23%** (giả định độc lập với số liệu để minh họa). Có thể kẻ một đường ngang `y=23\%` **trong mọi ô** với cùng màu/kiểu nét và chú giải “Target 23%”.

Không đặt một đường mục tiêu chỉ ở ô có thành tích tốt và bỏ khỏi ô còn lại. Nếu mục tiêu **khác theo thị trường** vì đặc thù nghiệp vụ, hãy ghi **giá trị riêng từng ô**; khi đó không nên đọc mọi khoảng cách đến mục tiêu như cùng một chuẩn kinh doanh.

## 7. Màu sắc, hình dạng và khả năng tiếp cận

**Small multiples thường cần ít màu hơn một biểu đồ nhiều đường.**

Trong biểu đồ chính, **mỗi ô chỉ có một đường tỷ lệ**, nên có thể dùng **một màu xanh nhất quán** cho tất cả thị trường. Tên ô xác định thị trường, không nhất thiết phải gán bốn màu.

Nếu mỗi ô đồng thời có **Control** và **Treatment**:

- Giữ **một màu riêng cho Control** và **một màu riêng cho Treatment** trên mọi ô.
- Tránh việc Control màu xanh ở ô này nhưng màu cam ở ô khác.
- Dùng **kiểu đường/marker khác nhau** ngoài màu (ví dụ Control nét đứt; Treatment nét liền) nếu cần dễ đọc cho người mù màu hoặc khi in đen trắng.
- Dùng chú giải chung, không cần lặp một legend quá lớn ở từng ô.
- Không dùng đỏ/xanh lá làm kênh truyền tin duy nhất, và kiểm tra tương phản chữ/nền.

### 7.1. Nguyên tắc trực quan hóa phục vụ quyết định

- **Không tạo điểm nhấn theo sở thích:** tô nổi một thị trường vì “cần đẩy KPI” có thể làm lệch cảm nhận. Nếu cần highlight, ghi rõ lý do.
- **Không thay đổi ý nghĩa màu theo kỳ:** màu “tăng tốt” và “giảm xấu” phải có định nghĩa; một số guardrail **giảm** mới tốt.
- **Đừng để màu thay con số:** hiển thị nhãn %, đơn vị hoặc tooltip nếu môi trường hỗ trợ.
- **Tránh hiệu ứng 3D, đổ bóng lớn, nền kẻ dày:** diện tích nhỏ cần ưu tiên đường và điểm dữ liệu.
- **Đảm bảo đọc được trên màn hình nhỏ:** ít cột hơn, tăng chiều cao ô; không thu mọi ô xuống kích cỡ quá nhỏ chỉ để giữ một hàng.

### 7.2. Mobile và trình bày báo cáo

Với bốn thị trường:

- Trên màn hình rộng: **2 cột × 2 hàng**.
- Trên màn hình hẹp: có thể **1 cột × 4 hàng**, giữ cùng miền y và thứ tự ô.
- Một biểu đồ chung ở trên hoặc một dòng tổng hợp có thể tóm tắt kết quả, nhưng không được thay thế việc so các nhóm.

**Không thay đổi trục y giữa desktop và mobile** chỉ vì chiều cao khung khác nhau; điều đó có thể khiến người xem hai nền tảng nhận ấn tượng khác nhau từ cùng dữ liệu.

## 8. Mẫu số và tỷ trọng: vẽ % không làm các nhóm có cùng độ tin cậy

Ở ví dụ chính, lượng user đủ điều kiện trên mỗi thị trường–tuần là:

| Thị trường | Eligible users/tuần | Tỷ trọng trong tổng 2.200 user–tuần |
|---|---:|---:|
| HCM | 1.000 | **45,45%** |
| HN | 600 | **27,27%** |
| DN | 400 | **18,18%** |
| CT | 200 | **9,09%** |
| **Tổng** | **2.200** | **100%** |

Vì vậy, **một điểm phần trăm ở HCM** liên quan nhiều user hơn một điểm phần trăm ở CT khi các mẫu số này ổn định. Small multiples ưu tiên **mỗi thị trường một ô bằng kích thước**, phù hợp để không bỏ qua nhóm nhỏ; nhưng **không nên đọc bốn ô như bốn phần đóng góp bằng nhau vào tổng**.

### 8.1. Tổng chuyển đổi mỗi tuần

| Tuần | Tổng eligible users | Tổng converted users | Tỷ lệ gộp **có trọng số** |
|---|---:|---:|---:|
| W1 | 2.200 | 450 | **20,45%** |
| W2 | 2.200 | 476 | **21,64%** |
| W3 | 2.200 | 502 | **22,82%** |
| W4 | 2.200 | 528 | **24,00%** |

Các phép tính:

\[
r_{\text{toàn bộ},W1}=\frac{200+120+100+30}{1000+600+400+200}
=\frac{450}{2200}\approx20{,}45\%.
\]

\[
r_{\text{toàn bộ},W4}=\frac{260+138+88+42}{2200}
=\frac{528}{2200}=24\%.
\]

Mức tăng tỷ lệ gộp:

\[
24{,}00\%-20{,}45\%
\approx\boxed{+3{,}55\ \text{điểm phần trăm}}.
\]

**Điều đáng chú ý:** Tỷ lệ chung tăng **khoảng 3,55 điểm phần trăm**, nhưng **DN giảm 3 điểm phần trăm** trong cùng kỳ. Small multiples giúp thấy xu hướng không đồng nhất mà chỉ báo tổng có thể che khuất.

### 8.2. Vì sao không lấy trung bình bốn tỷ lệ?

Ở W4, nếu lấy **trung bình không trọng số** của bốn tỷ lệ:

\[
\frac{26+23+22+21}{4}
=\boxed{23\%}.
\]

Nhưng tỷ lệ chuyển đổi **trên mọi người–tuần đủ điều kiện** là:

\[
\frac{260+138+88+42}{1000+600+400+200}
=\boxed{24\%}.
\]

Hai số khác nhau vì cách trọng số khác nhau:

- **23%**: trung bình tỷ lệ của **một thị trường chọn đều ngẫu nhiên trong bốn thị trường** (mỗi thị trường ngang trọng số).
- **24%**: tỷ lệ người dùng chuyển đổi của **tổng tất cả market-week ở W4** (trọng số theo số eligible user).

Không số nào “luôn đúng hơn”. **Tùy estimand**, cần chọn đúng một số và gắn nhãn; không vô tình dùng trung bình các ô làm “conversion tổng”.

### 8.3. Gộp qua nhiều tuần

Trên toàn bộ 16 dòng:

\[
\sum eligible=4\times2200=\boxed{8800\text{ lượt người–tuần}},
\]

\[
\sum converted=450+476+502+528=\boxed{1956\text{ lượt chuyển đổi theo người–tuần}}.
\]

Do đó:

\[
r_{4\text{ tuần}}=\frac{1956}{8800}\approx\boxed{22{,}23\%}.
\]

**Cực kỳ quan trọng:** `8.800` là tổng mẫu số **theo người–tuần**, không được tuyên bố có 8.800 **người duy nhất** nếu một người có thể xuất hiện trong nhiều tuần. Nếu mục tiêu là conversion trên **người duy nhất trong bốn tuần**, phải dựng lại bảng ở grain user–4-week và quy định mới cho tử/mẫu.

## 9. Chọn trục x đúng: tuần lịch, cohort week và khoảng cách thời gian

**Không phải dữ liệu nào có chữ “week” cũng đặt cạnh nhau như nhau.**

### 9.1. Tuần lịch

Ví dụ `calendar_week` có thể là tuần ISO theo múi giờ Việt Nam. Mọi thị trường cần:

- Cùng ranh giới tuần (Thứ Hai–Chủ nhật, nếu đã chọn).
- Cùng múi giờ và cách chuyển timestamp.
- Cùng chính sách sự kiện đến muộn, DST nếu có thị trường quốc tế.
- Cùng cửa sổ để một chỉ số của tuần có thể so giữa các vùng.

Nếu HCM tính theo giờ Việt Nam còn thị trường khác tính theo UTC, dữ liệu gần ranh giới tuần có thể bị đẩy sang kỳ khác. Một đường “đột biến thứ Hai” có thể là lỗi timezone.

### 9.2. Cohort week kể từ hành vi bắt đầu

Nếu câu hỏi là **retention theo số tuần kể từ đăng ký**, trục x phải là `week_since_signup=0,1,2,\ldots`, không phải tuần lịch W1/W2/W3. Mỗi cohort có lịch thực khác nhau nhưng được căn theo **tuổi cohort**.

Không xếp cohort chưa đủ tuổi vào tuần W4 với giá trị 0: **chưa có dữ liệu** không phải tỷ lệ giữ chân bằng 0.

### 9.3. Thiếu tuần không được nối vội

Nếu DN bị mất dữ liệu W3 do lỗi tracking:

- Không điền W3 = 0%.
- Không mặc định nối W2 tới W4 như có số đo W3.
- Dùng một **khoảng trống**, ký hiệu thiếu hoặc chú thích “thiếu tracking W3”, tùy khả năng công cụ.
- Quy tắc **nội suy** phải có cơ sở và được ghi rõ; không dùng giá trị nội suy như dữ liệu thật để ra quyết định.

Khi làm sạch, bảo toàn tập kỳ chuẩn W1–W4 bằng **calendar spine** hoặc reindex, và hiển thị missing là `NA`/`NaN`. Nếu biểu đồ tự bỏ tuần thiếu và co trục x, khoảng cách thời gian có thể trở nên sai.

## 10. Chọn nhóm để faceting: tránh quá nhiều ô và thiên lệch chọn lọc

Small multiples tốt khi có **số nhóm đủ để so nhưng vẫn đọc được**, chẳng hạn 4–12 nhóm tùy kích thước màn hình và số điểm/ô. Với hàng chục hoặc hàng trăm nhóm, có thể:

1. Chọn nhóm dựa trên **tiêu chí trước phân tích**, ví dụ top 8 thị trường theo eligible user, thêm “Nhóm khác”.
2. Cho phép người dùng **lọc theo khu vực hoặc phân khúc**, nhưng giữ quy tắc trục và so sánh nhất quán.
3. Sắp theo metric quan trọng và hiển thị subset, kèm thông báo về số nhóm ẩn.
4. Dùng heatmap hoặc bảng với sparkline khi muốn xem nhiều nhóm hơn trong diện tích nhỏ.

**Cảnh báo chọn top nhóm theo outcome:** Nếu chỉ vẽ “8 thị trường tăng nhanh nhất” sau khi nhìn dữ liệu rồi tuyên bố “mọi thị trường đều tăng”, đó là **selection bias trong cách kể chuyện**. Phải nói rõ vì sao nhóm được chọn và có bao nhiêu nhóm bị loại.

### 10.1. Facet một chiều hay hai chiều?

- **Facet theo thị trường:** mỗi ô một thị trường, đường là time series.
- **Facet theo thị trường × loại khách:** grid hai chiều có thể cho cấu trúc so sánh rõ hơn (ví dụ hàng thị trường, cột khách mới/cũ).
- **Facet theo nhiều metric khác đơn vị:** cân nhắc **mỗi metric một biểu đồ riêng**, không nên dùng cùng trục y cho % chuyển đổi và doanh thu triệu VND.

Đừng chia quá nhiều chiều đến mức mỗi ô chỉ còn một điểm; khi đó bảng hoặc heatmap có thể hiệu quả hơn.

### 10.2. Cấp độ gộp phải đúng

Một dashboard thị trường–tuần dùng tỷ lệ từ các user:

\[
\text{rate}_{market,week}
=\frac{\#\text{user converted}}
{\#\text{user eligible}}.
\]

Nếu dữ liệu gốc theo session, một user có năm phiên không được đếm thành năm user eligible. **Chuyển đúng grain trước khi facet**; nếu không, dù đồ thị đẹp và share axis chính xác, metric vẫn sai.

## 11. Small multiples và Simpson's paradox: phải thấy cấu trúc nhóm

Small multiples có thể làm lộ ra **khác biệt thành phần nhóm** mà chỉ số tổng che khuất. Xét **ví dụ độc lập** sau, **không liên quan dữ liệu thị trường–tuần ở mục 3**.

Giả sử hai cách tiếp cận A (control) và B (treatment) được quan sát ở **hai phân khúc có nhu cầu nền khác nhau**. Đây là bảng **mô tả**, không có bằng chứng ngẫu nhiên hóa.

| Phân khúc | Nhóm | Eligible users | Converted users | Conversion |
|---|---|---:|---:|---:|
| **Nhu cầu cao** | Control A | 100 | 72 | **72%** |
| Nhu cầu cao | Treatment B | 10 | 8 | **80%** |
| **Nhu cầu thấp** | Control A | 10 | 2 | **20%** |
| Nhu cầu thấp | Treatment B | 100 | 24 | **24%** |

Trong từng phân khúc:

- Nhu cầu cao: B **80%**, A **72%**, B cao hơn **8 điểm phần trăm**.
- Nhu cầu thấp: B **24%**, A **20%**, B cao hơn **4 điểm phần trăm**.

Nhưng tỷ lệ gộp không phân tầng:

\[
r_B=\frac{8+24}{10+100}
=\frac{32}{110}\approx29{,}09\%,
\]

\[
r_A=\frac{72+2}{100+10}
=\frac{74}{110}\approx67{,}27\%.
\]

\[
\Delta_{\mathrm{gộp}}
=29{,}09\%-67{,}27\%
\approx\boxed{-38{,}18\ \text{điểm phần trăm}}.
\]

**Bảng gộp cho thấy B thấp hơn**, trong khi **trong cả hai phân khúc B cao hơn**. Đây là một dạng **Simpson's paradox** do **cơ cấu nhóm khác nhau**. Mỗi ô nhỏ dùng cùng scale `0–100\%` và hai nhãn A/B có thể giúp nhận ra sự đảo chiều.

Tuy nhiên:

- **Đừng lấy ví dụ làm bằng chứng B có tác động nhân quả tốt hơn A**: dữ liệu quan sát có thể confounded, không có mô tả randomization, overlap và tính so sánh đầy đủ.
- Nếu muốn **hiệu ứng chuẩn hóa**, phải chọn **cùng phân bố phân khúc mục tiêu** cho A và B; không so hai nhóm đã có mix khác nhau rồi gọi đó là một causal ATE.
- Biểu đồ vẫn cần **mẫu số**: B ở nhóm nhu cầu cao chỉ có 10 user, nên 80% có độ bất định lớn hơn một tỷ lệ tương tự từ 1.000 user.

**Thông điệp:** Facet giúp phát hiện câu hỏi đáng đào sâu; nó **không tự giải quyết confounding, selection hay diễn giải nhân quả**.

## 12. Bất định và độ tin cậy: nên hiển thị những gì?

Nếu tỷ lệ thị trường–tuần được tính trên **toàn bộ tập eligible cố định của một kỳ**, mỗi số là một thống kê mô tả của kỳ đó. Nếu muốn suy rộng sang **quần thể/tương lai** hoặc xem số liệu như mẫu từ quá trình ngẫu nhiên, cần nêu **mô hình bất định**, không tự thêm dải 95% mà không có định nghĩa.

### 12.1. Cùng tỷ lệ, khác mẫu số

Hai nhóm đều có tỷ lệ 20%, nhưng:

- Nhóm A: `20/100=20\%`.
- Nhóm B: `200/1000=20\%`.

**Cùng vị trí trên trục y**, nhưng trong một mô hình lấy mẫu nhị thức độc lập, tỷ lệ từ `n=1000` thường có sai số chuẩn **nhỏ hơn** từ `n=100`. Vì vậy khi dùng small multiples cho quyết định rủi ro, nên hiển thị:

- **Tử số/mẫu số** trong ô hoặc tooltip.
- **CI** nếu có cơ sở thống kê và cần suy luận.
- **Ngưỡng mẫu tối thiểu** hoặc cảnh báo nhóm nhỏ.
- **Chất lượng logging**, tỷ lệ dữ liệu thiếu và phiên bản đo.

### 12.2. CI Wilson cho một tỷ lệ mô tả theo mô hình nhị thức

Dưới giả định `X\sim\operatorname{Binomial}(n,p)` phù hợp, đặt `\hat p=x/n` và `z\approx1{,}96` cho khoảng hai phía 95%:

\[
L,U=
\frac{\hat p+z^2/(2n)
\ \pm\ z\sqrt{\hat p(1-\hat p)/n+z^2/(4n^2)}}
{1+z^2/n},
\]

trong đó dấu trừ cho cận dưới, dấu cộng cho cận trên.

Ví dụ tính khoảng cho mỗi market–week có thể giúp thể hiện sự khác biệt độ bất định vì `n` khác nhau. Nhưng:

- Với **user lặp giữa các tuần**, không được coi toàn bộ 16 điểm **độc lập theo thời gian** khi kiểm định xu hướng.
- **Khoảng Wilson riêng lẻ chồng nhau hay không** không phải một phép kiểm định chính xác cho **hiệu ứng khác nhau giữa nhóm**.
- Nếu outcome phụ thuộc theo **chủ nhà, cụm hay ngày**, mô hình nhị thức IID có thể không thích hợp; cần uncertainty theo thiết kế.
- Nếu dữ liệu là toàn bộ population đóng của kỳ, CI **không** diễn giải như sai số đo cho tỷ lệ của tập đã quan sát; nó phản ánh mô hình suy luận tới quá trình/đơn vị khác.

### 12.3. Cách đưa CI lên nhiều ô mà vẫn đọc được

Có thể dùng điểm + thanh lỗi cho từng tuần, hoặc dải mờ quanh đường. Giữ:

- **Cùng mức CI** (ví dụ tất cả 95%).
- **Cùng công thức** tính trên mọi ô.
- **Cùng thang y** đủ chứa cả CI nếu mục đích so chiều rộng khoảng.
- Chú giải “95% Wilson interval” hoặc tên phương pháp tương ứng.
- Không lạm dụng dải màu che dữ liệu của những ô rất nhỏ; có thể tách biểu đồ uncertainty thành view riêng.

## 13. Python: dựng dữ liệu, kiểm tra chất lượng và tính đúng tỷ lệ

Đoạn mã sử dụng Python 3, **pandas**, **NumPy** và **Matplotlib**. Tất cả dữ liệu tự tạo trong bộ nhớ, không đọc file hay gọi API. Mục đích là tái hiện **chính xác 16 dòng đã công bố**, đối soát tổng và vẽ các ô có thang đo giống nhau.

```python
import numpy as np
import pandas as pd

# Grain: một dòng market x week.
df = pd.DataFrame(
    [
        ("HCM", 1, 1000, 200),
        ("HCM", 2, 1000, 220),
        ("HCM", 3, 1000, 240),
        ("HCM", 4, 1000, 260),
        ("HN",  1,  600, 120),
        ("HN",  2,  600, 126),
        ("HN",  3,  600, 132),
        ("HN",  4,  600, 138),
        ("DN",  1,  400, 100),
        ("DN",  2,  400,  96),
        ("DN",  3,  400,  92),
        ("DN",  4,  400,  88),
        ("CT",  1,  200,  30),
        ("CT",  2,  200,  34),
        ("CT",  3,  200,  38),
        ("CT",  4,  200,  42),
    ],
    columns=[
        "market", "week_num", "eligible_users", "converted_users"
    ],
)

market_order = ["HCM", "HN", "DN", "CT"]
week_order = [1, 2, 3, 4]

# 1. Validate grain/độ đầy đủ.
assert len(df) == 16
assert not df.duplicated(["market", "week_num"]).any()
assert set(df["market"]) == set(market_order)
assert set(df["week_num"]) == set(week_order)
assert not df.isna().any().any()
assert (df["eligible_users"] > 0).all()
assert (df["converted_users"] >= 0).all()
assert (
    df["converted_users"] <= df["eligible_users"]
).all()
assert (
    df.groupby("market")["week_num"].nunique() == 4
).all()

# 2. Rate tính từ tử số/mẫu số; đơn vị phần trăm.
df["conversion_pct"] = (
    100 * df["converted_users"] / df["eligible_users"]
)
df["week"] = "W" + df["week_num"].astype(str)

assert np.allclose(
    df.loc[df["market"] == "HCM", "conversion_pct"],
    [20, 22, 24, 26],
)
assert np.allclose(
    df.loc[df["market"] == "DN", "conversion_pct"],
    [25, 24, 23, 22],
)

# 3. Tính tổng trên từng tuần: tổng tử / tổng mẫu.
weekly = (
    df.groupby("week_num", as_index=True)[
        ["eligible_users", "converted_users"]
    ]
    .sum()
    .sort_index()
)
weekly["conversion_pct"] = (
    100 * weekly["converted_users"] / weekly["eligible_users"]
)

assert weekly["eligible_users"].tolist() == [2200] * 4
assert weekly["converted_users"].tolist() == [450, 476, 502, 528]
assert df["eligible_users"].sum() == 8800
assert df["converted_users"].sum() == 1956

overall_w1 = float(weekly.loc[1, "conversion_pct"])
overall_w4 = float(weekly.loc[4, "conversion_pct"])
assert np.isclose(overall_w1, 100 * 450 / 2200)
assert np.isclose(overall_w4, 24.0)

# 4. So sánh mean của tỷ lệ nhóm với tỷ lệ gộp có trọng số.
week4 = df.loc[df["week_num"] == 4]
unweighted_w4 = float(week4["conversion_pct"].mean())
weighted_w4 = float(
    100 * week4["converted_users"].sum()
    / week4["eligible_users"].sum()
)
assert np.isclose(unweighted_w4, 23.0)
assert np.isclose(weighted_w4, 24.0)

# 5. Mức thay đổi W4-W1 theo thị trường, đơn vị điểm phần trăm.
pivot = df.pivot(
    index="market", columns="week_num", values="conversion_pct"
)
delta_pp = pivot[4] - pivot[1]
expected_delta = {
    "HCM": 6.0, "HN": 3.0, "DN": -3.0, "CT": 6.0
}
for market, expected in expected_delta.items():
    assert np.isclose(delta_pp.loc[market], expected)

print("Tỷ lệ và tổng từng tuần:")
print(weekly)
print("W4 mean không trọng số:", unweighted_w4)
print("W4 gộp theo tử/mẫu:", weighted_w4)
print("W4 - W1, điểm phần trăm:")
print(delta_pp.reindex(market_order))
```

### 13.1. Tại sao nên kiểm tra trước khi vẽ?

Câu lệnh `df.duplicated(["market","week_num"])` bắt một lỗi phổ biến: sau khi join bảng nguồn, cùng một thị trường–tuần có thể xuất hiện nhiều lần và bị vẽ chồng điểm hoặc nhân số liệu. `eligible_users > 0` ngăn phép chia không xác định; `converted ≤ eligible` bắt lỗi tử số quá mẫu.

**Nhưng assert không tự kiểm tra tính đúng nghiệp vụ**: cần đối chiếu định nghĩa user eligible, booking hợp lệ, cửa sổ tuần và liệu một user có thể thuộc hai thị trường trong cùng kỳ.

### 13.2. Nếu dữ liệu gốc là event

Hãy tạo bảng **một dòng/user–market–week** trước, rồi tính `COUNT(DISTINCT user_id)` cho eligible và số user converted trong cùng tập eligible. Dùng **left join** từ eligible sang kết quả, không inner join chỉ giữ user có booking.

Đừng viết `COUNT(booking_id)/COUNT(session_id)` rồi đặt tên là `user_conversion_rate`: đó là metric khác. Cũng không tự thay `missing` bằng `0` khi tracking chưa đủ kỳ.

## 14. Python: vẽ small multiples với shared x/y axes

Đoạn tiếp theo sử dụng `df` đã dựng ở mục 13; **không phải dữ liệu mới**. Mọi ô có chung trục x W1–W4 và y từ **0% tới 30%**.

```python
import matplotlib.pyplot as plt

fig, axes = plt.subplots(
    nrows=2,
    ncols=2,
    figsize=(12, 7),
    sharex=True,
    sharey=True,
    constrained_layout=True,
)

for ax, market in zip(axes.flat, market_order):
    data = (
        df.loc[df["market"] == market]
          .sort_values("week_num")
    )

    ax.plot(
        data["week_num"],
        data["conversion_pct"],
        marker="o",
        linewidth=2.2,
        color="#2769A2",  # Một màu, cùng ý nghĩa trên mọi ô.
    )
    ax.set_title(
        f"{market} | n={int(data['eligible_users'].iloc[0]):,}/tuần"
    )

    # BẤT BIẾN giữa 4 ô:
    ax.set_xlim(0.8, 4.6)
    ax.set_ylim(0, 30)
    ax.set_xticks([1, 2, 3, 4], ["W1", "W2", "W3", "W4"])
    ax.set_yticks([0, 10, 20, 30])
    ax.grid(axis="y", alpha=0.25)
    ax.tick_params(labelbottom=True, labelleft=True)

    # Chỉ gắn nhãn điểm cuối để giảm rối.
    last_pct = float(data["conversion_pct"].iloc[-1])
    ax.text(
        4.08, last_pct, f"{last_pct:.0f}%",
        va="center", color="#2769A2",
    )

fig.suptitle(
    "Tỷ lệ người dùng chuyển đổi — so sánh 4 thị trường",
    fontsize=14,
)
fig.supxlabel("Tuần (W1–W4)")
fig.supylabel("Conversion rate (%)")
plt.show()
```

**Kỳ vọng khi nhìn biểu đồ:** bốn ô HCM, HN, DN, CT có cùng tỷ lệ y 0–30%, thời gian W1–W4; DN đi xuống, ba thị trường khác đi lên. Điểm cuối có nhãn 26%, 23%, 22%, 21%.

**Không có sự khác biệt số học giữa ô vẽ và bảng**: `data["conversion_pct"]` được tính cùng một hàm `100×converted/eligible` đã kiểm tra. Không cần tự nhập lại một mảng tỷ lệ khác chỉ để vẽ, vì điều đó làm tăng nguy cơ bảng và biểu đồ lệch nhau.

### 14.1. Vẽ một đường tổng để đặt bên cạnh small multiples

Nếu muốn giải thích **vì sao dashboard tổng tăng nhưng DN giảm**, có thể dùng một biểu đồ tổng **riêng** bên cạnh bốn ô:

```python
fig, ax = plt.subplots(figsize=(7, 3.5))

ax.plot(
    weekly.index,
    weekly["conversion_pct"],
    marker="o",
    linewidth=2,
    color="#2769A2",
)
ax.set_xticks([1, 2, 3, 4], ["W1", "W2", "W3", "W4"])
ax.set_xlim(0.8, 4.2)
ax.set_ylim(0, 30)
ax.set_yticks([0, 10, 20, 30])
ax.set_ylabel("Conversion rate (%)")
ax.set_xlabel("Tuần")
ax.set_title("Tỷ lệ gộp: tổng converted / tổng eligible")
ax.grid(axis="y", alpha=0.25)
plt.show()
```

Không dùng tỷ lệ gộp **24%** làm đường “trung bình bốn thị trường” ở W4, vì trung bình không trọng số của bốn ô là **23%**. Phải ghi “gộp có trọng số theo eligible users”.

### 14.2. Tại sao không dùng `free_y` mặc định?

Nếu thay `ax.set_ylim(0,30)` bằng `ax.set_ylim(data.min()-1,data.max()+1)` riêng từng ô, sự khác biệt mức độ bị phóng đại và độ dốc không còn so được bằng mắt. Chỉ dùng khi mục tiêu là hình dạng và ghi chú rõ; không trình bày nó như biểu đồ so mức chuyển đổi giữa thị trường.

## 15. Python mở rộng: dùng seaborn FacetGrid

Một công cụ chuyên biệt cho faceting là `seaborn.relplot()`. Khi chọn `col="market"`, thư viện tạo các ô dựa trên dữ liệu long-form.

```python
import seaborn as sns
import matplotlib.pyplot as plt

g = sns.relplot(
    data=df,
    x="week_num",
    y="conversion_pct",
    col="market",
    col_order=market_order,
    col_wrap=2,
    kind="line",
    marker="o",
    estimator=None,  # Mỗi market-week đã có đúng một rate.
    height=3,
    aspect=1.25,
    facet_kws={"sharex": True, "sharey": True},
)

g.set_titles("{col_name}")
g.set_axis_labels("Tuần", "Conversion rate (%)")
g.set(xlim=(0.8, 4.2), ylim=(0, 30))

for ax in g.axes.flat:
    ax.set_xticks([1, 2, 3, 4], ["W1", "W2", "W3", "W4"])
    ax.set_yticks([0, 10, 20, 30])
    ax.tick_params(labelbottom=True, labelleft=True)
    ax.grid(axis="y", alpha=0.2)

g.figure.suptitle(
    "Small multiples (chung thang đo)", y=1.03
)
plt.show()
```

**Lưu ý về input:** `estimator=None` hợp lý vì data đã tổng hợp đúng **một dòng cho mỗi market–week**. Nếu còn nhiều dòng/user, cần quyết định aggregate theo **tử số/mẫu số đúng KPI**; không nhờ `seaborn` mặc định lấy trung bình session-level rồi gọi đó là tỷ lệ user.

**Không cần dùng đồng thời Matplotlib và seaborn trong một báo cáo thật**: hai đoạn là hai cách vẽ tương đương để học. Chọn một cách, giữ cùng semantics.

## 16. R: dùng ggplot2 facet_wrap với thang đo cố định

Trong R, cấu trúc long-form tương tự. Đoạn code xây **đúng 16 dòng**, đối soát số học rồi vẽ.

```r
library(ggplot2)

df <- data.frame(
  market = rep(c("HCM", "HN", "DN", "CT"), each = 4),
  week_num = rep(1:4, times = 4),
  eligible_users = rep(c(1000L, 600L, 400L, 200L), each = 4),
  converted_users = c(
    200L, 220L, 240L, 260L,  # HCM
    120L, 126L, 132L, 138L,  # HN
    100L,  96L,  92L,  88L,  # DN
     30L,  34L,  38L,  42L   # CT
  )
)

df$market <- factor(
  df$market,
  levels = c("HCM", "HN", "DN", "CT")
)

stopifnot(
  nrow(df) == 16L,
  !anyDuplicated(df[c("market", "week_num")]),
  all(df$eligible_users > 0),
  all(df$converted_users >= 0),
  all(df$converted_users <= df$eligible_users),
  sum(df$eligible_users) == 8800L,
  sum(df$converted_users) == 1956L
)

df$conversion_pct <- (
  100 * df$converted_users / df$eligible_users
)

# Tổng theo tuần: tổng tử / tổng mẫu.
weekly <- aggregate(
  cbind(eligible_users, converted_users) ~ week_num,
  data = df,
  FUN = sum
)
weekly$conversion_pct <- (
  100 * weekly$converted_users / weekly$eligible_users
)

stopifnot(
  identical(weekly$eligible_users, rep(2200L, 4)),
  identical(weekly$converted_users, c(450L, 476L, 502L, 528L)),
  isTRUE(all.equal(weekly$conversion_pct[4], 24))
)

# Facet: luôn dùng scales="fixed", cùng miền y 0..30.
g <- ggplot(
  df, aes(x = week_num, y = conversion_pct, group = 1)
) +
  geom_line(color = "#2769A2", linewidth = 0.8) +
  geom_point(color = "#2769A2", size = 2.2) +
  geom_text(
    data = subset(df, week_num == 4),
    aes(label = sprintf("%.0f%%", conversion_pct)),
    color = "#2769A2",
    hjust = -0.25,
    show.legend = FALSE
  ) +
  facet_wrap(
    ~ market, ncol = 2, scales = "fixed", drop = FALSE
  ) +
  scale_x_continuous(
    breaks = 1:4, labels = paste0("W", 1:4)
  ) +
  scale_y_continuous(
    breaks = c(0, 10, 20, 30),
    labels = function(v) paste0(v, "%")
  ) +
  coord_cartesian(
    xlim = c(0.8, 4.6), ylim = c(0, 30)
  ) +
  labs(
    title = "Tỷ lệ chuyển đổi qua 4 tuần",
    subtitle = "Mỗi ô một thị trường; chung y-axis 0–30%",
    x = "Tuần",
    y = "Conversion rate (%)"
  ) +
  theme_minimal() +
  theme(panel.grid.minor = element_blank())

print(g)
```

**Giải thích các lựa chọn:**

- `factor(levels=...)` cố định thứ tự ô, không để thứ tự biến đổi theo chữ cái hoặc số liệu mỗi lần chạy.
- `facet_wrap(..., scales="fixed")` là mặc định **đúng cho so mức giữa nhóm**.
- `coord_cartesian(ylim=c(0,30))` tạo miền y giống nhau; `xlim` chừa chỗ nhãn điểm cuối.
- `geom_text()` chỉ nhãn ở W4, tránh 16 nhãn chồng nhau trong bốn ô.
- Biểu đồ dùng cùng một color cho cùng loại chuỗi, không cần legend thị trường vì **mỗi ô đã có tên thị trường**.

Nếu muốn so tỷ lệ **theo giới khách mới/quay lại**, có thể tạo thêm biến `segment` và dùng `facet_grid(rows=vars(segment), cols=vars(market))`, nhưng phải làm rõ **mẫu số từng segment** và bố cục có còn đọc được không.

### 16.1. R: tính chênh lệch theo từng thị trường

```r
first <- subset(df, week_num == 1,
                c("market", "conversion_pct"))
last <- subset(df, week_num == 4,
               c("market", "conversion_pct"))

diffs <- merge(
  first, last,
  by = "market",
  suffixes = c("_w1", "_w4")
)
diffs$delta_pp <- (
  diffs$conversion_pct_w4 - diffs$conversion_pct_w1
)

expected <- c(HCM = 6, HN = 3, DN = -3, CT = 6)
for (m in names(expected)) {
  actual <- diffs$delta_pp[as.character(diffs$market) == m]
  stopifnot(isTRUE(all.equal(as.numeric(actual), expected[[m]])))
}

print(diffs)
```

Để báo cáo, ghi **+6 điểm phần trăm**, không ghi “+6%”. Nếu cần tỷ lệ **tăng tương đối**, phải dùng `(r_{W4}-r_{W1})/r_{W1}` và ghi thang đo khác.

## 17. Đúng biểu đồ cho đúng kiểu so sánh

Small multiples không bắt buộc phải là line chart. Quyết định theo câu hỏi và biến:

| Câu hỏi | Dạng nhiều ô phù hợp | Điều giữ nhất quán |
|---|---|---|
| Tỷ lệ theo tuần của từng thị trường | **Line chart** theo thời gian | Cùng x/y, cùng chuẩn lịch, cùng KPI và mẫu số. |
| Chỉ so một giá trị của nhiều danh mục theo khu vực | **Dot plot hoặc bar** mỗi ô | Cùng miền y/x; bar nên có zero baseline, danh mục cùng thứ tự. |
| Phân phối thời gian hoàn tất booking theo thị trường | **Histogram** cùng bins | Cùng ranh giới bin, chiều rộng bin, đơn vị và định nghĩa denominator. |
| So hai biến liên tục theo nhóm, ví dụ chi phí và số booking | **Scatterplot** theo ô | Cùng miền trục x/y, đơn vị và cách xử lý ngoại lệ. |
| Theo giờ × ngày trong mỗi thị trường | **Heatmap** theo ô | Cùng colormap và **cùng colorbar limits**, không tự chuẩn hóa riêng từng ô. |
| So thứ hạng/chênh lệch W4−W1 của nhiều khu vực | **Diverging dot/lollipop** | Trục delta chung, zero reference, giá trị điểm phần trăm. |
| Nhiều nhóm × nhiều mốc, ít chỗ | **Heatmap tổng** hoặc bảng có conditional formatting | Thang màu, thứ tự và thiếu dữ liệu thống nhất. |

### 17.1. Histogram faceting: cùng bins là điều bắt buộc khi so hình dạng

Nếu HCM dùng các bin 0–5–10–15 phút còn HN dùng 0–2–4–6 phút, chiều cao cột và số cột khó so trực tiếp. Khi làm histogram phân phối:

- Dùng **chung bin edges**, không chỉ chung số bins.
- Chọn cùng miền x, đơn vị phút.
- Phân biệt **count** với **density** hoặc tỷ lệ phần trăm.
- Nếu số quan sát khác nhau mạnh, cân nhắc chuẩn hóa để so **hình dạng**, đồng thời hiển thị `n` để người xem không quên quy mô.

### 17.2. Scatter small multiples: cùng x/y và mẫu hỗ trợ

Hai thị trường có thể có cùng tương quan nhưng dải giá trị chi quảng cáo hoàn toàn khác. Nếu mỗi ô tự zoom x/y, người xem có thể cho rằng xu hướng và mức độ tương đương.

- Giữ chung trục để so **mức độ và phạm vi**.
- Nếu dùng trendline, nêu cùng phương pháp fit và tránh suy nhân quả từ đường hồi quy.
- Hiển thị mẫu số, vùng ngoại suy và điểm cực đoan.
- Đừng loại ngoại lệ một ô và giữ nguyên ở ô khác mà không giải thích.

### 17.3. Heatmap faceting: colorbar đóng vai trò trục y

Hai ô heatmap có cùng màu đỏ đậm nhưng thư viện tự normalize:

- Ô A: đỏ đậm = 80%.
- Ô B: đỏ đậm = 20%.

Người xem sẽ **sai** nếu hiểu đỏ đậm hai ô là cùng mức độ. Khi so mức tuyệt đối, dùng **cùng giá trị min/max màu** và chú giải chung. Nếu scale riêng để khám phá cấu trúc từng nhóm, ghi rõ không so màu giữa ô.

## 18. Missing values, nhóm nhỏ và giới hạn đạo đức của cách trình bày

### 18.1. Missing không phải zero

- `eligible_users=0`: conversion rate **không xác định**, không đặt bằng 0%.
- `converted_users=0` và `eligible_users>0`: conversion rate **0%** là một giá trị hợp lệ nếu hệ thống ghi nhận outcome đầy đủ.
- Không đủ thời gian theo dõi hoặc lỗi log: ghi `NA` và chú thích, không vẽ thành 0%.

Khi dữ liệu thiếu theo thị trường–tuần, hãy giữ vị trí ô và vị trí tuần để **không làm nhóm trông có kỳ khác**. Nếu hoàn toàn thiếu một thị trường, có thể hiển thị panel “Không đủ dữ liệu” thay vì xóa nhóm và dịch vị trí các ô.

### 18.2. Ngưỡng mẫu nhỏ và quyền riêng tư

Khi faceting theo khu vực rất nhỏ, sản phẩm nhạy cảm hoặc nhóm khách hiếm:

- Không hiển thị **số đếm quá nhỏ có thể nhận diện người dùng** nếu không được phép theo chính sách quản trị dữ liệu.
- Có thể gộp nhóm/suppress ô theo ngưỡng đã được phê duyệt, nhưng **không được ghi suppressed thành 0**.
- Dùng chú thích “dữ liệu không hiển thị vì mẫu nhỏ” và nêu tổng có/không bao gồm các nhóm bị ẩn.
- Không gộp số liệu ở mức làm lộ thông tin từ phép trừ giữa các ô/tổng.

Những ràng buộc này không phải “trang trí”, mà là một phần chất lượng và trách nhiệm khi công bố phân tích.

### 18.3. Không chọn cỡ ô dựa trên thành tích rồi gọi đó là small multiples ngang nhau

Có thể dùng diện tích panel theo quy mô user trong một thiết kế đặc biệt, nhưng khi đó kích thước trở thành **một mã hóa dữ liệu khác**. Nếu mục tiêu là so **xu hướng** giữa nhóm, ô cùng kích thước thường dễ đọc và công bằng hơn. Nếu mục tiêu là lượng tác động đến tổng, nên thêm **một biểu đồ đóng góp hoặc bảng volume**, không âm thầm làm ô nhóm lớn to hơn.

## 19. Những lỗi thường gặp khi vẽ small multiples

| Lỗi | Vì sao nguy hiểm? | Cách sửa |
|---|---|---|
| Mỗi ô tự đặt `ylim` khác nhau nhưng không chú thích | Độ dốc/biên độ theo pixel không còn so được. | Dùng `fixed scales`; ghi rõ nếu chỉ xem hình dạng. |
| Một ô là %, ô khác là số lượng | Không cùng đơn vị so sánh. | Chuẩn hóa KPI/đơn vị; tách metric khác nhau. |
| Lấy trung bình bốn tỷ lệ làm tỷ lệ toàn hệ thống | Bỏ trọng số người dùng; W4 sai 23% vs 24%. | Tính `SUM(converted)/SUM(eligible)`. |
| Dùng số booking làm tử số user conversion | Một user có nhiều booking bị nhân. | Dựng đúng grain user–week. |
| Biểu đồ cột cắt trục y | Phóng đại độ dài cột và chênh lệch. | Bắt đầu 0 khi dùng bar. |
| Mỗi heatmap có colorbar tự normalize | Cùng màu không còn cùng giá trị. | Dùng chung `vmin/vmax` và legend. |
| Histogram khác bin edges | Phân phối khó so đúng. | Cố định bins và miền x. |
| Nối W2→W4 qua W3 thiếu dữ liệu | Ngụ ý có quan sát liên tục, che lỗi tracking. | Giữ missing và ghi chú/đứt đoạn. |
| Sắp xếp thị trường lại mỗi kỳ theo KPI mà không nói rõ | Vị trí ô đổi, khó nhận ra xu hướng lâu dài. | Giữ thứ tự cố định hoặc ghi rõ quy tắc sort. |
| Chọn chỉ nhóm tăng mạnh | Dashboard tạo chuyện kể có lợi, bỏ nhóm giảm. | Nêu tiêu chí chọn, số nhóm bị loại. |
| Dùng nhiều màu khi chỉ có một đường mỗi ô | Tăng gánh nặng chú giải không cần thiết. | Một màu nhất quán, tiêu đề panel xác định nhóm. |
| Chỉ tô đỏ/xanh lá để biểu diễn tăng/giảm | Khó đọc với người mù màu/in đơn sắc; “giảm” có thể tốt ở guardrail. | Thêm dấu, nhãn và ý nghĩa nghiệp vụ. |
| Xóa panel thiếu dữ liệu | Có thể khiến người xem tưởng nhóm không tồn tại. | Panel thông báo thiếu số liệu. |
| Biến thiếu thành 0% | Tạo giảm giả, có thể tác động quyết định. | Phân biệt NA, 0 hợp lệ và dữ liệu chưa trưởng thành. |
| Các panel có cửa sổ theo dõi khác nhau | So những quần thể chưa cùng thời gian. | Chốt cutoff và maturity đồng nhất. |
| Chỉ vẽ % mà bỏ `n` | Nhóm nhỏ trông đáng tin như nhóm lớn. | Nhãn n, cảnh báo CI/độ bất định phù hợp. |
| Dùng CI khác mức giữa các ô | Đánh tráo ý nghĩa độ bất định. | Giữ cùng mức và phương pháp. |
| Thấy đường tăng rồi kết luận do tính năng mới | Xu hướng mô tả không nhận diện tác động nhân quả. | Thiết kế A/B/quasi-experiment có giả định rõ. |
| Quá nhiều ô li ti trên mobile | Không đọc nổi nhãn, hình dạng biến mất. | 1 cột trên mobile, phân trang/lọc, giữ scale. |
| Dùng facet trên event thô thay vì metric aggregate | Mean của event không nhất thiết là rate theo user. | Tính từ tử/mẫu đúng grain trước. |

## 20. Quy trình sản xuất một báo cáo small multiples có thể kiểm toán

```mermaid
flowchart TD
    A["Câu hỏi và quyết định kinh doanh"] --> B["Xác định KPI, unit và grain"]
    B --> C["Chốt nhóm, trục thời gian và quần thể"]
    C --> D["Làm sạch, khóa, outcome maturity, missing"]
    D --> E["Tổng hợp tử số / mẫu số đúng định nghĩa"]
    E --> F["QA số học từng nhóm và tỷ lệ gộp có trọng số"]
    F --> G["Chọn chart type, thứ tự facet và fixed axes"]
    G --> H["Nhãn, n, mốc tham chiếu và uncertainty"]
    H --> I["QA accessibility, mobile và small cells"]
    I --> J["Diễn giải: xu hướng chung và ngoại lệ từng nhóm"]
    J --> K["Khuyến nghị + giới hạn + bước xác minh"]
```

### 20.1. Checklist trước khi gửi dashboard

1. **Câu hỏi:** biểu đồ dùng để so mức tuyệt đối, sự thay đổi, biến động hay phân phối?
2. **Grain:** mỗi dòng trong chart là gì? Có trùng `(market,week)` hoặc join nhân dòng không?
3. **KPI:** tử/mẫu, đơn vị và cửa sổ có giống nhau giữa mọi ô?
4. **Maturity:** mọi tuần đều đủ thời gian theo dõi? Có event đến muộn hoặc khác timezone?
5. **Nhóm:** toàn bộ thị trường mục tiêu đã được đưa vào? Có loại nhóm sau khi xem kết quả không?
6. **Tỷ lệ gộp:** có tính `SUM(numerator)/SUM(denominator)`? Ghi đúng người–tuần hay người duy nhất?
7. **Trục:** tất cả panel có chung x/y và tick khi muốn so mức? Bar bắt đầu tại 0?
8. **Màu:** một màu mang một ý nghĩa; có nhãn để không dựa vào màu một mình?
9. **Nhãn:** tên thị trường, đơn vị %, n, nguồn, thời kỳ và phiên bản pipeline đầy đủ?
10. **Khoảng bất định:** có cần không? Công thức và thiết kế phụ thuộc đã được xét?
11. **Missingness:** khác 0 thật? Ô suppressed có ký hiệu thay vì bằng 0?
12. **Tính sử dụng:** 2×2 trên desktop, 1×4 trên mobile; chữ và marker vẫn đọc được?
13. **Đối soát:** các giá trị trong chart, bảng, KPI tổng và phần diễn giải có khớp?
14. **Giới hạn:** có tránh suy nhân quả từ mô tả, tránh cherry-picking và nói rõ điểm cần kiểm chứng?

### 20.2. Bộ kiểm tra nhanh sau mỗi lần cập nhật

Với nguồn dữ liệu tự động hàng tuần, cần kiểm tra:

- Các thị trường mới/biến mất so với danh sách panel định trước.
- Một thị trường có số lượng eligible giảm đột ngột nhưng converted không đổi.
- Dòng bị nhân do mapping user→market nhiều giá trị.
- Tỷ lệ vượt 100% hoặc mẫu số 0.
- Trục tự mở rộng vì một giá trị outlier, làm mọi panel khác gần như đường ngang.
- Tỷ lệ missing theo thị trường/tuần và cutoff giờ.
- Sự thay đổi logic SQL/ETL làm KPI lịch sử bị viết lại.
- Hệ thống hiển thị đúng **phiên bản dữ liệu** và thời điểm cập nhật.

Không cần chạy thuật toán phát hiện ngoại lệ phức tạp để làm những kiểm tra cơ bản này: trước hết phải có định nghĩa và quy tắc nhất quán.

## 21. Cách diễn giải kết quả để ra khuyến nghị có căn cứ

### 21.1. Một đoạn báo cáo ngắn, đúng với dữ liệu minh họa

> “Trong bộ dữ liệu giả định bốn thị trường × bốn tuần, small multiples với cùng trục **0–30%** cho thấy tỷ lệ chuyển đổi **HCM tăng từ 20% lên 26% (+6 điểm phần trăm)**, **HN từ 20% lên 23% (+3)**, **CT từ 15% lên 21% (+6)**, còn **DN giảm từ 25% xuống 22% (−3)**. Chỉ số gộp theo số user–tuần tăng từ **450/2.200 ≈20,45%** lên **528/2.200 =24%**, tương đương **+3,55 điểm phần trăm**, nhưng không nên lấy xu hướng tổng thay cho từng thị trường. Đề xuất tiếp theo là kiểm tra chất lượng log, cơ cấu người dùng và các thay đổi vận hành ở **DN**; đồng thời theo dõi mẫu số của **CT** vì chỉ có 200 eligible user/tuần. Những đường này là **mô tả**, chưa chứng minh nguyên nhân của thay đổi.”

### 21.2. Một quyết định đúng có thể là “đi kiểm tra” chứ không phải rollout

Biểu đồ phát hiện DN giảm không có nghĩa “DN làm việc kém” hoặc “cần áp dụng tính năng X ngay ở DN”. Trước khi hành động:

- Xem **trạng thái logging** và denominator DN có thay đổi định nghĩa hay không.
- Phân tích cohort/nguồn traffic, phân khúc khách mới/cũ, kênh marketing và mùa vụ.
- Kiểm tra độ bất định và mức thay đổi đủ lớn về kinh tế.
- Nếu muốn kết luận một tính năng gây ra khác biệt, xây **thử nghiệm ngẫu nhiên phù hợp** hoặc chiến lược suy luận nhân quả được nhận diện.
- Chốt chỉ số theo dõi, người chịu trách nhiệm và ngưỡng thay đổi cho kỳ tiếp theo.

Đó là cách chuyển trực quan hóa thành **khuyến nghị có căn cứ** thay vì một kết luận nhanh từ hình dạng đường.

## 22. Bài tập thực hành

**Dữ liệu ở phần này dùng đúng bộ 16 dòng 4 thị trường × 4 tuần ở mục 3**, trừ bài được ghi là **kịch bản độc lập**. Hãy tự tính trước khi mở phần đáp án.

**Bài 1 — Định nghĩa.** Small multiples khác một biểu đồ chồng bốn đường ở điểm nào? Nêu hai lợi ích và một rủi ro.

**Bài 2 — Đúng trục.** Nếu mỗi ô tự dùng `ymin,ymax` theo dữ liệu, tại sao thay đổi +3 điểm phần trăm ở HN có thể trông lớn bằng +6 điểm phần trăm ở HCM? Nêu cách sửa.

**Bài 3 — KPI và grain.** Một user tạo ba booking trong W1. Nếu KPI là “người dùng đủ điều kiện có ≥1 booking”, user ấy góp bao nhiêu vào `converted_users` của market–week?

**Bài 4 — Số liệu HCM.** Tính tỷ lệ W1 và W4 từ `200/1000` và `260/1000`; thay đổi theo **điểm phần trăm** và tương đối so với W1 là bao nhiêu?

**Bài 5 — Diễn biến DN.** Liệt kê bốn tỷ lệ của DN và xác định thị trường tăng/giảm từ W1 đến W4.

**Bài 6 — Tổng theo tuần.** Tính tổng eligible và converted của W2 và W3, rồi tính tỷ lệ gộp đúng cho hai tuần.

**Bài 7 — Không trọng số vs có trọng số.** Vì sao trung bình bốn tỷ lệ W4 là 23% trong khi tỷ lệ gộp là 24%? Hai số đại diện cho hai estimand nào?

**Bài 8 — Gộp bốn tuần.** Tính `SUM(converted)` và `SUM(eligible)`. Có thể gọi tổng 8.800 là “8.800 người duy nhất” không? Vì sao?

**Bài 9 — Thứ tự ô.** Nếu muốn dashboard ổn định qua nhiều tuần, nên xếp theo thứ tự cố định hay xếp lại theo tỷ lệ mỗi tuần? Khi chọn sắp theo KPI, phải ghi chú gì?

**Bài 10 — Line vs bar.** Vì sao với bar, y-axis nên bắt đầu từ 0, còn với line có thể cân nhắc cắt trục nhưng phải giữ cùng miền giữa các ô?

**Bài 11 — Thị trường nhỏ.** Nếu CT có 200 eligible user/tuần và HCM 1.000, hai ô có nên có cùng chiều cao hay tỉ lệ kích thước ô theo n? Cần thêm thông tin gì để người xem cân nhắc độ chắc chắn?

**Bài 12 — Missing.** DN không có dữ liệu W3 do lỗi tracking. Có nên thay bằng 0% hoặc tự nối W2 tới W4 như có số thật không? Nêu cách thể hiện trung thực.

**Bài 13 — Heatmap.** Hai heatmap dùng riêng min/max khiến đỏ đậm ở ô A = 80%, ô B = 20%. Vấn đề ở đâu? Hãy nêu quy tắc thiết kế.

**Bài 14 — Histogram.** Hai thị trường có histogram thời gian hoàn tất khác độ rộng bin. Tại sao không thể so chiều cao cột trực tiếp? Làm thế nào để so hình dạng?

**Bài 15 — Simpson (kịch bản độc lập).** Với bảng ở mục 11, tính tỷ lệ gộp Control/Treatment và so dấu của hiệu gộp với hiệu trong từng nhóm nhu cầu.

**Bài 16 — Python QA.** Viết hai câu lệnh để kiểm tra một dòng duy nhất cho mỗi `(market,week_num)` và `converted_users ≤ eligible_users`.

**Bài 17 — R Facet.** Trong `ggplot2`, tham số nào giúp cố định y-axis giữa các ô? Làm sao cố định thứ tự HCM, HN, DN, CT?

**Bài 18 — Đọc small multiples.** Viết hai câu về việc tỷ lệ gộp tăng nhưng DN giảm. Có thể nói DN giảm do một chiến dịch quảng cáo không? Vì sao?

**Bài 19 — Accessibility.** Nếu mỗi ô có hai đường Control và Treatment, hãy mô tả một quy tắc màu/kiểu đường và một cách gắn nhãn để biểu đồ vẫn đọc được khi in đen trắng.

**Bài 20 — Kế hoạch dashboard.** Lập một danh sách ngắn gồm **data contract**, **layout**, **QA**, **interpretation** cho báo cáo bốn thị trường. Nêu ít nhất một bước phát hiện lệch mẫu số hoặc missing.

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

- **Bài 1:** Mỗi nhóm một ô cùng ngữ pháp đồ thị. Ít giao đường/giảm rối, so hình dạng nhiều nhóm; rủi ro **thang đo không nhất quán** hoặc quá nhiều ô.
- **Bài 2:** Vì mọi miền được kéo giãn tới gần kín chiều cao panel, độ dốc theo pixel không còn tương ứng chênh lệch thực; dùng **fixed y-axis**, ví dụ 0–30%.
- **Bài 3:** Chỉ **1** vào `converted_users` của tuần/thị trường; phải khử trùng theo user ở grain đã định.
- **Bài 4:** HCM W1 =20%, W4 =26%, thay đổi **+6 điểm phần trăm**; tương đối `(26−20)/20=30\%`.
- **Bài 5:** DN 25%, 24%, 23%, 22%, thay đổi **−3 điểm phần trăm**; ba thị trường còn lại tăng (HCM +6, HN +3, CT +6).
- **Bài 6:** Mỗi tuần eligible = 2.200; W2 converted=`220+126+96+34=476` ⇒ `476/2200≈21,64\%`; W3 converted=`240+132+92+38=502` ⇒ `502/2200≈22,82\%`.
- **Bài 7:** `(26+23+22+21)/4=23\%` đặt **trọng số bằng nhau cho thị trường**; `(260+138+88+42)/2200=24\%` đặt **trọng số theo eligible users**.
- **Bài 8:** `converted=1956`, `eligible=8800` ⇒ tỷ lệ gộp ≈22,23%. Đây là **lượt người–tuần**, không phải người duy nhất nếu một user có thể ở nhiều tuần.
- **Bài 9:** Thường dùng thứ tự **cố định** để dễ đối chiếu dashboard dài hạn; nếu sort theo KPI, ghi rõ “xếp theo W4 giảm dần” và kỳ của quy tắc.
- **Bài 10:** Chiều dài bar biểu diễn giá trị từ baseline nên cắt 0 tạo méo; line mã hóa vị trí/xu hướng, có thể cắt trục khi có lý do nhưng cần cùng miền và ghi chú.
- **Bài 11:** Có thể dùng ô **cùng kích thước** để so xu hướng công bằng; thêm `n`, chất lượng dữ liệu và CI theo mô hình phù hợp (CT mẫu nhỏ hơn nên thường bất định hơn).
- **Bài 12:** Không. Dùng `NA`/khoảng trống và chú thích lỗi tracking; nếu nội suy phải nói rõ và không coi là số quan sát thật.
- **Bài 13:** Cùng màu không cùng giá trị do normalize riêng; dùng **chung colorbar min/max** khi so mức giữa ô.
- **Bài 14:** Bin khác bề rộng làm count/density không cùng đơn vị diện tích; cố định **bin edges** và chuẩn hóa count/density theo mục đích, báo `n`.
- **Bài 15:** B gộp `32/110≈29,09\%`; A gộp `74/110≈67,27\%`, B thấp hơn ≈38,18 điểm phần trăm, trong khi B **cao hơn ở cả hai phân khúc** (+8 và +4). Không tự suy nhân quả.
- **Bài 16:** `assert not df.duplicated(["market", "week_num"]).any()` và `assert (df["converted_users"] <= df["eligible_users"]).all()`.
- **Bài 17:** `facet_wrap(~ market, scales="fixed")`; dùng `factor(market, levels=c("HCM","HN","DN","CT"))`.
- **Bài 18:** Tỷ lệ gộp W1≈20,45% → W4=24%, nhưng DN 25%→22%. Không đủ căn cứ nói do quảng cáo vì còn confounding, mùa vụ, traffic mix và lỗi dữ liệu có thể có.
- **Bài 19:** Ví dụ Control luôn nét đứt, Treatment luôn nét liền và cùng bộ màu ở mọi ô; đặt legend chung và nhãn cạnh điểm cuối.
- **Bài 20:** Data contract: grain market–week, tử/mẫu user, cùng thời gian; layout 2×2 fixed 0–30%, thứ tự cố định; QA duplicates/eligible>0/missing/weighted totals; interpretation nêu tăng gộp, DN giảm, kiểm tra nguyên nhân, không kết luận causal.

</details>

## Ghi nhớ

- **Small multiples là một phép so sánh có cấu trúc**, không chỉ cách chia màn hình. Giữ **cùng chart type, thời gian, KPI, thang trục và ngữ nghĩa màu** để khác biệt hình ảnh thực sự đến từ dữ liệu.
- Với câu hỏi **so mức độ tuyệt đối**, ưu tiên **fixed y-axis**; bar dùng mốc 0, histogram dùng chung bins, heatmap dùng chung color scale. `free_y` có thể hữu ích khi so hình dạng nhưng phải ghi rõ không so độ cao giữa các ô.
- **Đúng grain và mẫu số** là điều kiện trước khi vẽ: conversion/user không phải booking/session. Tỷ lệ tổng nên tính **`SUM(converted)/SUM(eligible)`**, không lấy mean các tỷ lệ nhóm khi số lượng nhóm khác nhau.
- Trong bộ số liệu giả định, tỷ lệ gộp tăng khoảng **+3,55 điểm phần trăm**, nhưng **DN giảm 3 điểm phần trăm**; small multiples giúp thấy vấn đề bị số tổng che khuất.
- Nhãn **n, CI/uncertainty, missingness, tính riêng tư và accessibility** quan trọng như màu hay bố cục. Không biến missing thành 0%, không chọn chỉ nhóm tăng và không dùng biểu đồ mô tả để khẳng định nhân quả.
- Kết quả trực quan hóa tốt cần dẫn tới **câu hỏi kiểm chứng và quyết định có căn cứ**, đồng thời nói rõ giới hạn dữ liệu và khả năng suy luận.

