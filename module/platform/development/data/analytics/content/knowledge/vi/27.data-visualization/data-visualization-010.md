# Tránh biểu đồ ba chiều, trục gây hiểu nhầm và quá nhiều chi tiết

Một biểu đồ có thể dùng **dữ liệu đúng, công thức đúng** nhưng vẫn dẫn người đọc tới **kết luận sai**. Khi các cột được dựng thành khối ba chiều, góc nhìn có thể che bớt giá trị hoặc làm khối ở phía trước trông lớn hơn. Khi trục tung bắt đầu gần giá trị nhỏ nhất, chênh lệch vài điểm phần trăm có thể bị mô tả như một bước nhảy khổng lồ. Khi trang báo cáo chứa quá nhiều nhãn, đường lưới, màu và chú giải, người ra quyết định khó nhận ra điều thực sự cần hành động.

Trong **DATA_ANALYTICS**, mục đích của trực quan hóa không phải chỉ “làm biểu đồ đẹp”. Đó là **chuyển câu hỏi kinh doanh thành phân tích dữ liệu có căn cứ**, dùng Python hoặc R để đối soát và mô tả, rồi trình bày cho người khác thấy **mức độ, xu hướng, tương quan, độ bất định và giới hạn diễn giải** mà dữ liệu thực sự hỗ trợ.

Bài thuộc chương **Trực quan hóa dữ liệu**, tập trung ba nguy cơ:

1. **Hình học không cần thiết:** dùng 3D làm méo nhận thức diện tích, thể tích và độ dài.
2. **Trục không trung thực hoặc thiếu ngữ cảnh:** cắt gốc ở biểu đồ cột, chọn tỉ lệ khó hiểu, hai trục tung tùy tiện, trục thời gian không đúng khoảng.
3. **Quá nhiều chi tiết:** nhãn và hiệu ứng trang trí che thông điệp, gây quá tải nhận thức và làm người đọc khó kiểm tra dữ liệu.

Toàn bộ ví dụ bên dưới là **số liệu học tập tổng hợp về một nền tảng cho thuê giả định**, không phải số liệu kinh doanh thật. Phần mã tạo biểu đồ là **ví dụ để người học chạy trong môi trường Python/R của mình**; trước khi dùng với dữ liệu thực, cần kiểm tra nguồn, tính đầy đủ, chất lượng đo lường và quyền sử dụng dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **câu hỏi cần trả lời** với **loại biểu đồ** và chọn hình thức 2D phù hợp.
2. Giải thích vì sao **3D pie, 3D bar và góc phối cảnh** thường làm khó so sánh định lượng.
3. Nhận ra **biểu đồ cột bị cắt gốc trục**, so sánh diện tích sai, tỉ lệ trục không đều và đường thời gian bị kéo giãn.
4. Dùng **trục bắt đầu tại 0** cho biểu đồ mà **độ dài cột biểu diễn giá trị**, và biết vì sao biểu đồ đường/điểm đôi khi có thể thu hẹp phạm vi trục nếu **công khai và hợp lý**.
5. Trình bày tỷ lệ, điểm phần trăm và phần trăm thay đổi tương đối **đúng đơn vị**.
6. Tránh **dual y-axis** khiến hai chuỗi không cùng thang bị hiểu nhầm có quan hệ.
7. Giảm **chartjunk**: hiệu ứng 3D, đổ bóng, lưới dày, nhiều màu vô nghĩa, nhãn lặp và legend khó tra.
8. Thiết kế **small multiples**, nhãn trực tiếp và phân cấp thị giác, không xóa thông tin cần thiết như mẫu số hay độ bất định.
9. Kiểm tra khả năng đọc trên màn hình nhỏ, độ tương phản, chế độ in đen trắng và người có khó khăn phân biệt màu.
10. Dùng **pandas/matplotlib** và **base R** để xây biểu đồ phù hợp và kiểm thử dữ liệu trước khi trình bày.
11. Phân biệt **biến động quan sát** với **tác động nhân quả** và biết khi nào nên thêm khoảng tin cậy/đường tham chiếu.
12. Đưa ra **quyết định báo cáo** có thể kiểm toán: người đọc thấy đúng đại lượng, đúng phạm vi và không bị dẫn dắt bởi hình thức.

## 2. Đi từ quyết định kinh doanh tới thông điệp hình ảnh

Giả sử nhóm sản phẩm muốn đánh giá: **“Tỷ lệ người tìm thuê gửi ít nhất một yêu cầu liên hệ hợp lệ đang thay đổi như thế nào ở kênh Organic và Paid?”**

Một dashboard tốt cần giúp trả lời:

- Hai kênh có **tỷ lệ gửi liên hệ** ở mức nào?
- Tỷ lệ có **tăng/giảm theo tuần** không, và có khác giữa hai kênh không?
- Mức khác biệt được đo bằng **điểm phần trăm** hay **phần trăm tương đối**?
- Mỗi điểm dữ liệu dựa trên **bao nhiêu người**, có thiếu dữ liệu hay thay đổi đo lường không?
- Kết quả mô tả đã đủ cho **quyết định kinh doanh** nào, còn câu hỏi nhân quả nào chưa thể trả lời?

Đặt câu hỏi này trước khi chọn 3D, bar, line hay scatter. Một biểu đồ nhìn ấn tượng nhưng khiến người xem khó đọc tỷ lệ hoặc hiểu sai chênh lệch **không phải trực quan hóa tốt**.

### 2.1. Hợp đồng đo lường của ví dụ

| Trường | Định nghĩa |
| --- | --- |
| Đơn vị | Một người tìm thuê trong **một tuần và một kênh** |
| `week` | W1–W6, sáu tuần liên tiếp, khoảng thời gian bằng nhau |
| `channel` | `Organic` và `Paid`, xác định theo **quy tắc attribution cố định** |
| `users` | Số **người duy nhất** đủ điều kiện được quan sát trong tuần–kênh |
| `valid_contacts` | Số người trong cùng tập `users` có **ít nhất một** yêu cầu liên hệ hợp lệ |
| `conversion_rate` | `valid_contacts/users`, nếu `users>0` và log đầy đủ |
| Phạm vi | Dữ liệu tổng hợp dùng để học, không đại diện toàn bộ thị trường thuê |
| Trạng thái outcome | Trong bộ ví dụ, giả định **đủ tuần, đủ log** và không có trạng thái không biết |
| Câu hỏi chính | **Mức và xu hướng tỷ lệ**, không phải “kênh nào gây ra hiệu quả cao hơn” |

Trong cùng một tuần, giả định mỗi người được gán **một kênh attribution** để tránh đếm đôi. Giữa các tuần, một người **có thể xuất hiện nhiều lần**; vì vậy 6 tuần không được tự coi là sáu mẫu hoàn toàn độc lập nếu làm kiểm định xu hướng. Nếu hệ thống thật có người đổi kênh trong tuần hoặc tracking thiếu, phải chốt cách xử lý trước khi tính tỷ lệ.

## 3. Bộ dữ liệu học tập: 6 tuần × 2 kênh

Tất cả các số dưới đây đều là **số lượng người**, không phải số lượt click hoặc số contact event.

| Tuần | Organic: người | Organic: người liên hệ | Organic: tỷ lệ | Paid: người | Paid: người liên hệ | Paid: tỷ lệ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **W1** | 1.000 | 200 | **20%** | 800 | 144 | **18%** |
| **W2** | 1.050 | 210 | **20%** | 900 | 171 | **19%** |
| **W3** | 1.100 | 231 | **21%** | 1.000 | 190 | **19%** |
| **W4** | 1.150 | 253 | **22%** | 1.100 | 209 | **19%** |
| **W5** | 1.200 | 264 | **22%** | 1.200 | 240 | **20%** |
| **W6** | 1.250 | 300 | **24%** | 1.300 | 260 | **20%** |

**Đối soát theo kênh:**

\[
\sum users_{\mathrm{Organic}}=6.750,\quad
\sum contacts_{\mathrm{Organic}}=1.458.
\]
\[
\sum users_{\mathrm{Paid}}=6.300,\quad
\sum contacts_{\mathrm{Paid}}=1.214.
\]
\[
\sum users_{\mathrm{all}}=13.050,\quad
\sum contacts_{\mathrm{all}}=2.672.
\]

Tỷ lệ tổng hợp **có trọng số theo số quan sát người–tuần**:

\[
r_{\mathrm{Organic,all}}=1.458/6.750=21{,}6\%.
\]
\[
r_{\mathrm{Paid,all}}=1.214/6.300\approx19{,}27\%.
\]
\[
r_{\mathrm{all}}=2.672/13.050\approx20{,}48\%.
\]

**Không** lấy trung bình không trọng số của sáu tỷ lệ tuần rồi tự gọi là tỷ lệ toàn kỳ, vì mỗi tuần có mẫu số khác nhau. Trong ví dụ, trung bình số học của sáu tỷ lệ Organic là **21,5%**, còn tỷ lệ gộp theo quan sát người–tuần là **21,6%**. Hai đại lượng trả lời hai câu hỏi khác nhau. Do một người có thể được tính trong nhiều tuần, **13.050 là tổng các mẫu số theo tuần–kênh, không mặc nhiên là 13.050 người duy nhất trong toàn kỳ**; tương tự, 2.672 là tổng số lần người–tuần có chuyển đổi, không nhất thiết là 2.672 người khác nhau.

### 3.1. Ba phát biểu đúng từ bảng

1. Tỷ lệ Organic tăng từ **20% ở W1** lên **24% ở W6**, tức **+4 điểm phần trăm** hoặc **tăng 20% tương đối so W1**.
2. Tỷ lệ Paid tăng từ **18% ở W1** lên **20% ở W6**, tức **+2 điểm phần trăm** hoặc **tăng khoảng 11,1% tương đối so W1**.
3. Ở **W6**, Organic là **24%** và Paid **20%**, chênh **+4 điểm phần trăm**.

Ba phát biểu mô tả này **không chứng minh Organic gây chuyển đổi cao hơn Paid**. Người đến từ hai kênh có thể khác nhu cầu, thiết bị, nguồn traffic, mùa vụ hoặc đặc điểm tài khoản. Một đồ thị không thay thế thiết kế nhân quả.

## 4. Ba cách hình ảnh có thể thay đổi câu chuyện dù dữ liệu không đổi

| Kỹ thuật thiếu phù hợp | Điều người xem dễ cảm nhận | Vấn đề gốc |
| --- | --- | --- |
| **3D bars/pie** | Khối phía trước hoặc lát phía dưới trông lớn hơn | Phối cảnh, thể tích, diện tích/độ dài không còn dễ so |
| **Cột với trục y bắt đầu gần 20%** | 24% trông nhiều lần lớn hơn 20% | Chiều dài vẽ từ một baseline tùy ý |
| **Trục không đều / đảo chiều không rõ** | Xu hướng tăng trông dốc hơn hoặc chuyển thành giảm | Người đọc mặc định khoảng cách đều và chiều tăng thông thường |
| **Hai trục y với các miền tùy chọn** | Hai chuỗi “đi cùng nhau” dù khác đơn vị | Tương quan thị giác do người thiết kế chọn scales |
| **Quá nhiều màu/nhãn/đổ bóng** | Mọi điểm đều có vẻ quan trọng, không thấy thông điệp | Tải nhận thức và phân cấp thị giác kém |
| **Chọn điểm bắt đầu/kết thúc thuận lợi** | Xu hướng có vẻ ổn định hoặc bùng nổ | Thiếu bối cảnh về thời gian và dữ liệu bị loại |

Nhận biết ba nhóm lỗi giúp kiểm toán cả **biểu đồ đã có** lẫn thiết kế trước khi chia sẻ.

## 5. Tại sao biểu đồ 3D thường làm sai việc đọc dữ liệu?

Biểu đồ 3D thêm một **chiều không chứa biến cần đo**. Với tỷ lệ chuyển đổi theo kênh, dữ liệu có ba thành phần:

- **Tuần:** trục thời gian hoặc vị trí ngang.
- **Kênh:** nhóm/category.
- **Tỷ lệ:** vị trí dọc hoặc chiều dài cột.

Không cần thêm **chiều sâu ảo** để biểu diễn một đại lượng thứ tư. Khi biến thứ ba chỉ là phối cảnh, người xem phải suy diễn:

1. Cột ở xa bị thu nhỏ vì góc nhìn hay thật sự nhỏ hơn?
2. Mặt sau của khối có bị cột khác che khuất?
3. Nên so **chiều cao mặt trước**, **chiều cao tại vị trí phía sau**, **diện tích bề mặt** hay **thể tích**?
4. Hai khối có cùng baseline và cùng tỉ lệ nhìn không?

Chiều sâu, đổ bóng và góc camera làm tăng chi phí giải mã mà không tăng thông tin. Với bài toán **so sánh tỷ lệ 20% và 24%**, biểu đồ 2D có cùng trục và nhãn thường giúp đọc nhanh, chính xác hơn.

### 5.1. 3D bar: cột phía trước che cột phía sau

Một hệ biểu đồ 3D có thể đặt W1–W6 trên trục x, hai kênh theo chiều sâu, tỷ lệ theo trục z. Những cột **phía sau** có thể bị che, các mặt trên và góc nghiêng khiến độ dài khó đo, còn đường lưới thường xa điểm dữ liệu.

**Thay thế:** dùng **line chart 2D** cho hai chuỗi theo thời gian, hoặc **hai small multiples** Organic/Paid với chung trục y. Nếu chỉ so W6, dùng **hai thanh ngang bắt đầu từ 0** hoặc **dot plot** với nhãn trực tiếp.

### 5.2. 3D pie: mặt nghiêng làm lát phía trước trông rộng hơn

Biểu đồ pie 3D còn thêm **thành bánh** và chiều sâu. Lát nằm gần người xem có thể chiếm diện tích nhìn lớn hơn lát nằm phía sau, dù góc ở mặt trên phản ánh tỷ lệ khác. Hiệu ứng đổ bóng hoặc nổ lát (*exploded slices*) càng làm một mục nổi bật bất cân xứng.

**Thay thế:** nếu cần nhìn **cơ cấu một tổng**, dùng **bar 2D sắp theo giá trị** hoặc **100% stacked bar** khi ít nhóm. Với các tỷ lệ gần nhau hoặc nhiều nhóm, bar/dot plot thường giúp so sánh chính xác hơn pie.

### 5.3. Một ngoại lệ không nên biến thành mặc định

3D **có ích** khi ba trục thực sự là ba kích thước không gian cần hiểu, chẳng hạn mô hình hình học, kiến trúc hoặc một bản đồ thể tích chuyên môn. Nhưng **ba biến thống kê** chưa đủ lý do dùng 3D, vì scatter 3D trên mặt phẳng 2D vẫn có thể che điểm và khó so khoảng cách. Nếu 3D thật sự cần, hãy cho phép xoay, có nhãn/trục rõ và cung cấp góc nhìn 2D bổ sung.

## 6. Ví dụ độc lập: cơ cấu bốn nguồn và chiếc pie ba chiều

Xét một bộ số liệu **độc lập với bảng Organic/Paid**: 100 yêu cầu hỗ trợ được chia theo bốn nguồn được ghi nhận:

| Nguồn | Yêu cầu | Tỷ trọng |
| --- | ---: | ---: |
| Tìm kiếm | 40 | **40%** |
| Mạng xã hội | 30 | **30%** |
| Giới thiệu | 20 | **20%** |
| Trực tiếp | 10 | **10%** |
| **Tổng** | **100** | **100%** |

Điều người đọc cần biết là **40 > 30 > 20 > 10** và “Tìm kiếm đóng góp 40/100 yêu cầu”. Một pie 3D dễ làm lát 30% ở tiền cảnh trông lớn gần bằng hoặc hơn 40% ở hậu cảnh tùy góc nhìn.

Một bar 2D sắp giảm dần:

~~~text
Tìm kiếm     ████████  40
Mạng xã hội  ██████    30
Giới thiệu   ████      20
Trực tiếp    ██        10
             (mỗi █ = 5 yêu cầu)
~~~

**Cách đọc có thể kiểm chứng:** mọi thanh bắt đầu từ cùng một baseline 0, độ dài tỷ lệ với **số yêu cầu**, và nhãn ghi đúng số. Trong triển khai hình ảnh chính thức, dùng trục có thang chia hoặc nhãn số đầy đủ thay vì để độ dài các ký tự văn bản làm phép đo chính.

**Không trộn** 100 yêu cầu hỗ trợ này với 13.050 quan sát người–tuần hoặc 2.672 quan sát người–tuần có chuyển đổi của ví dụ sáu tuần. Chúng là **hai tình huống học tập khác nhau**, không chung mẫu số.

## 7. Biểu đồ cột bị cắt trục: 20% thành một phần năm của 24%?

Đặt cạnh hai tỷ lệ Organic:

- **W1 = 20%**.
- **W6 = 24%**.

Chênh lệch là **+4 điểm phần trăm**; tỷ số mức **24/20 = 1,2**, nghĩa là W6 cao hơn W1 **20% tương đối**.

Nếu **bar chart** có gốc trục y ở **0%**, chiều cao hai cột lần lượt tỷ lệ với 20 và 24; tỷ lệ chiều cao là **24/20 = 1,2**.

Nhưng nếu trục y được đặt từ **19% đến 25%**, chiều cao tính từ đáy của vùng vẽ:

\[
h_{W1}=20-19=1,\qquad h_{W6}=24-19=5.
\]
\[
h_{W6}/h_{W1}=5.
\]

Nhìn trên biểu đồ, cột W6 có thể trông **cao gấp năm lần** cột W1, dù **tỷ lệ chuyển đổi thật chỉ bằng 1,2 lần**. Đây là một ví dụ rõ về **độ dài cột bị méo do baseline tùy ý**.

### 7.1. Nguyên tắc đối với bar và column

**Khi chiều dài thanh/cột mã hóa độ lớn của một đại lượng không âm, hãy bắt đầu trục định lượng từ 0.** Đó là lý do thị giác: người đọc đánh giá độ dài từ một mốc chung. Cắt baseline đi làm độ dài không còn tỷ lệ với giá trị.

Trong trường hợp tỷ lệ:

- **Bar 0–30%** vẫn có gốc 0, có thể phù hợp nếu mục đích là so mức khoảng 20% và chú thích rõ.
- **Bar 0–100%** thể hiện vị trí so với tỷ lệ tối đa có thể, phù hợp khi cần bối cảnh toàn bộ tỷ lệ.
- Tránh **bar 19–25%** nếu người đọc dựa vào độ dài cột để đánh giá mức.

Không phải mọi loại biểu đồ đều bắt buộc có trục bắt đầu từ 0; **đặc điểm mã hóa độ dài** mới là yếu tố quyết định.

### 7.2. Với giá trị âm và số dư

Nếu biểu đồ so **chênh lệch** như **−2, +1, +4 điểm phần trăm**, mốc hợp lý là **0 của chênh lệch**. Cột âm kéo về bên trái/dưới 0 và cột dương kéo về bên phải/trên 0. Không chọn baseline 1 hoặc −3 tùy kết quả để làm một nhóm nổi bật hơn.

### 7.3. Một ví dụ dễ bị đọc sai về phần trăm

Viết “Organic tăng **4%**” khi đi từ 20% lên 24% là **không chính xác nếu ý nói thay đổi tuyệt đối**:

\[
24\%-20\%=\boxed{4\ \text{điểm phần trăm}},
\]
\[
\frac{24\%-20\%}{20\%}=\boxed{20\%\ \text{tăng tương đối}}.
\]

Trục đúng mà chú thích sai đơn vị vẫn có thể gây hiểu nhầm. Cần ghi **“Tỷ lệ chuyển đổi (%)”** trên trục và **“+4 điểm phần trăm”** trên phần diễn giải.

## 8. Biểu đồ đường có cần bắt đầu từ 0?

**Không phải lúc nào cũng cần.** Line chart mã hóa giá trị chủ yếu bằng **vị trí và độ dốc**, không chỉ bằng chiều dài một thanh từ gốc 0. Khi cần đọc sự thay đổi nhỏ quanh 20%, phạm vi y có thể thu hẹp **nếu được công khai, nhất quán và phù hợp câu hỏi**.

Ví dụ:

| Cách đặt y cho chuỗi Organic W1–W6 | Được phép về mặt kỹ thuật? | Khi nào hợp lý? | Rủi ro cần nêu |
| --- | --- | --- | --- |
| **0–100%** | Có | Cần đặt kết quả trong toàn miền xác suất | Biến động vài điểm phần trăm có thể gần như phẳng |
| **0–30%** | Có | Cần so mức của hai kênh; giữ gốc 0 | Vẫn nhấn vào mức hơn chi tiết dao động |
| **15–26%** | Có, với cảnh báo | Cần đọc xu hướng và thay đổi từng tuần | Độ dốc trông lớn hơn; phải để nhãn trục rõ |
| **19–25%** | Có thể quá cực đoan | Chỉ cho mục đích phân tích chi tiết, có bối cảnh đi kèm | Dễ tạo ấn tượng biến động bùng nổ |
| **Không có nhãn/số mốc y** | Không phù hợp | — | Người xem không biết tỷ lệ thật |

**Thực hành tốt:** nếu dùng line chart y **15–26%**, đặt chú thích “Trục y được thu hẹp để xem thay đổi tuần; Organic từ 20% đến 24% (+4 điểm phần trăm)”, và nếu cần bối cảnh, đặt **một thước mức 0–100%** hoặc bảng giá trị ngắn bên cạnh.

### 8.1. Tránh vẽ quá nhiều ý từ hình dạng đường

Trong bộ học tập, Organic tăng từ 20% lên 24%, Paid từ 18% lên 20% trong sáu tuần. Không nên viết “tăng đột biến” chỉ vì trục y được phóng to. Nên viết **“Organic tăng 4 điểm phần trăm từ W1 tới W6; Paid tăng 2 điểm phần trăm”** và ghi nhận đây là mô tả, chưa là chứng minh tác động của marketing hay UX.

### 8.2. Dùng cùng scale khi so các small multiples

Nếu làm hai biểu đồ nhỏ Organic và Paid để so xu hướng, một biểu đồ y **18–24%** còn biểu đồ kia y **18–20%** có thể khiến độ biến thiên Paid trông lớn bằng Organic dù biên độ chỉ bằng nửa. Để **so sánh biên độ**, nên dùng **cùng phạm vi y** và cùng hệ thống tick. Nếu cố ý dùng trục khác, phải làm rõ **không so được độ dốc thị giác** giữa các panel.

## 9. Trục thời gian phải giữ khoảng cách thật

Đường nối có ý nghĩa khi x thể hiện **thời gian liên tiếp** hoặc thứ tự có cơ sở. Với **W1–W6**, ta giả định các tuần liên tiếp và **khoảng cách thời gian bằng nhau**, nên mỗi cặp tuần liền nhau được cách đều.

Nhưng dữ liệu thật có thể được thu ở ngày 1, 2, 10, 11, 30. Nếu vẽ năm điểm **cách đều nhau** và gọi trục x là ngày, đường dốc không còn thể hiện thay đổi **trên một đơn vị thời gian** đúng.

**Quy tắc:**

1. Nếu khoảng quan sát **không đều**, dùng ngày/giờ thật trên trục định lượng thời gian.
2. Không nối qua **khoảng mất dữ liệu dài** mà không cho thấy khoảng trống hoặc trạng thái thiếu.
3. Ghi rõ **timezone, tuần bắt đầu ngày nào, chính sách chốt sự kiện trễ** nếu ảnh hưởng quyết định.
4. Dùng **bảng hoặc dot plot** khi các danh mục không có thứ tự nội tại thay vì nối chúng bằng line chart.
5. Nếu so nhiều kỳ, giữ cách định nghĩa tuần/tháng **nhất quán**, không trộn tuần đủ bảy ngày với tuần mới chỉ chạy hai ngày.

### 9.1. Missing không phải 0

Nếu W4 của Paid bị mất log, không được vẽ **0%** rồi nối đường tạo một “đáy vực” giả. Dữ liệu thiếu cần giữ **NA/NULL**, có annotation, khoảng trống hoặc quy tắc nội suy được biện hộ. **0%** chỉ đúng khi có đủ mẫu số, log đầy đủ và thật sự không có người chuyển đổi.

## 10. Trục log, tỷ lệ và thang đo không tuyến tính

**Trục log** có thể hữu ích khi dữ liệu trải rộng nhiều bậc độ lớn, chẳng hạn số lượt xem từ hàng trăm đến hàng triệu, và câu hỏi là thay đổi **theo tỷ lệ nhân**. Trên log scale, khoảng cách giữa 100 và 1.000 có cùng độ dài với khoảng giữa 1.000 và 10.000 nếu dùng cùng cơ số.

Nhưng với tỷ lệ chuyển đổi 18–24% của bài, log axis thường **không cần thiết**:

- Người đọc có thể tưởng khoảng cách trục vẫn là chênh lệch tuyệt đối đều.
- Log không định nghĩa được ở **0** và **giá trị âm** nếu không có xử lý riêng.
- Một hiệu số **+4 điểm phần trăm** không phải cùng ý nghĩa với một tỷ số nhân.

Nếu dùng log vì có lý do chuyên môn, phải ghi **“Trục y dạng log”**, các tick là giá trị thực, giải thích cách đọc thay đổi và không lặng lẽ bỏ số 0/âm.

### 10.1. Không tùy ý chọn căn bậc hai/diện tích cho bubble chart

Với bubble chart, nếu **diện tích vòng tròn** mã hóa giá trị `v`, bán kính cần tỷ lệ với `\sqrt{v}` (vì diện tích `\pi r^2`). Nếu bán kính trực tiếp tỷ lệ với `v`, **diện tích tăng theo bình phương v**, làm nhóm lớn trông quá áp đảo. Với biểu đồ cần so giá trị chính xác, **dot/bar** thường tốt hơn bubble có quá nhiều kích thước.

## 11. Hai trục tung dễ tự tạo “tương quan”

Giả sử dashboard muốn xem **lượng người dùng** và **tỷ lệ chuyển đổi** trong cùng một hình. Đây là hai đại lượng khác đơn vị:

- `users`: người.
- `conversion_rate`: tỷ lệ người, đơn vị **%**.

Nếu vẽ một line users trên trục y trái và một line tỷ lệ trên trục y phải, người thiết kế có thể chọn **giới hạn từng trục tùy ý** để hai đường cùng đi lên, cắt nhau ở một điểm hoặc trông song song.

**Điểm giao của hai đường khác đơn vị không có ý nghĩa toán học cố định.** Nó phụ thuộc cách chọn hai trục và chiều cao vùng vẽ, không phải bằng chứng “traffic gây conversion” hoặc “có một ngưỡng tối ưu”.

### 11.1. Thay thế dual axis

- **Hai biểu đồ xếp dọc** dùng chung trục thời gian: trên là số người, dưới là tỷ lệ; mỗi trục có đơn vị rõ.
- **Bảng số ngắn** cho kỳ W1 và W6 nếu người đọc chỉ cần hai mốc.
- **Scatter plot** (users trên x, rate trên y) nếu câu hỏi thật sự là **mối liên hệ** giữa volume và rate, với đủ điểm và phân biệt kênh.
- **Chỉ số chuẩn hóa base=100** cho cả hai chuỗi nếu mục đích là so **tốc độ thay đổi tương đối**, nhưng phải ghi công thức, base period và không lẫn với giá trị tuyệt đối.

Nếu bắt buộc dùng dual axis, cần giữ hai nhãn đơn vị, ticks/legend rõ, chú thích rằng **độ dốc và giao điểm không trực tiếp so được**; tránh dùng nó làm bằng chứng về tương quan.

## 12. Đảo chiều trục và sắp xếp danh mục có chủ đích

**Trục đảo chiều** đôi khi hợp lý, chẳng hạn thứ hạng 1 tốt hơn 10, độ sâu dưới mực nước biển hoặc tọa độ màn hình. Nhưng với “tỷ lệ chuyển đổi tăng lên là tốt”, trục y tăng từ trên xuống dưới **không có giải thích** có thể khiến xu hướng tăng bị đọc thành giảm.

**Đối với danh mục:**

- **Thời gian:** giữ đúng thứ tự W1→W6.
- **Thứ hạng hoặc quy trình:** giữ thứ tự có ý nghĩa nghiệp vụ.
- **Nguồn hỗ trợ trong ví dụ độc lập:** có thể **sắp giảm dần theo số lượng 40/30/20/10** để dễ so.
- **Organic/Paid:** giữ cùng thứ tự/nhãn/màu trên mọi biểu đồ của báo cáo.

Không tùy tiện đổi thứ tự A/B giữa các panel chỉ vì muốn làm người dùng nhìn vào một biến thể mong muốn. Trong biểu đồ stacked, đổi thứ tự lớp còn làm các phần giữa khó so vì mất baseline chung.

## 13. Tỷ lệ phải mang theo mẫu số

Hai điểm dữ liệu **20%** có thể có độ tin cậy khác nhau:

- **2/10 người** chuyển đổi: 20%.
- **2.000/10.000 người** chuyển đổi: 20%.

Biểu đồ chỉ hiển thị “20%” có thể khiến hai ước lượng trông tương đương về mức chắc chắn, dù **mẫu số rất khác**. Với dữ liệu khảo sát/thử nghiệm hoặc mẫu nhỏ, nên hiển thị `n`, khoảng tin cậy hoặc một chỉ báo độ bất định phù hợp.

Trong bộ học tập, `n` của Organic tăng từ **1.000 ở W1** lên **1.250 ở W6**, Paid từ **800** lên **1.300**. Nếu chỉ nhìn đường tỷ lệ mà không có mẫu số, ta chưa biết khối lượng người thay đổi theo thời gian.

### 13.1. Không nhân số sự kiện thành số người

Một người có thể gửi ba yêu cầu liên hệ. Nếu outcome là **có ít nhất một yêu cầu hợp lệ**, tử số **không** là số event liên hệ mà là số người có sự kiện. Đây là vấn đề **ngữ nghĩa metric**, không phải chuyện hình thức.

Với cùng một tập số liệu, vẽ “số contact event/người” và “% người có contact” có thể cho hai hình rất khác. Hãy đặt **metric contract** trước khi đặt trục.

## 14. Nhiều chi tiết chưa chắc nhiều thông tin

Chartjunk là những thành phần hình ảnh không giúp người đọc hiểu hoặc kiểm tra số liệu mà còn che thông điệp:

- Nền gradient, hoa văn, viền dày, shadow hoặc khối 3D.
- Lưới dọc/ngang ở **mọi pixel** dù chỉ có sáu điểm dữ liệu.
- Mỗi điểm một màu và một hình marker khác nhau khi chỉ có hai kênh.
- Nhãn giá trị trên **mọi điểm**, thêm bảng dữ liệu đầy đủ và legend lặp cùng thông tin.
- Nhiều đường tham chiếu, mũi tên, icon hoặc emoji không gắn với câu hỏi.
- Tiêu đề chung chung “Data Analytics Overview” thay vì câu trả lời chính.
- Các hiệu ứng động làm người đọc chú ý sự chuyển động hơn mức dữ liệu.

**Tối giản không có nghĩa xóa mọi thông tin.** Cần giữ những thứ giúp nhận dạng đúng: tên metric, đơn vị, mốc thời gian, thang trục, nguồn, sample size và bất định khi liên quan.

### 14.1. Thứ bậc thị giác trước khi trang trí

Một bố cục rõ nên có:

1. **Tiêu đề trả lời câu hỏi**, ví dụ “Organic tăng 4 điểm phần trăm từ W1 đến W6”.
2. **Một hình chính** cho mức/xu hướng.
3. **Nhãn trục và nhãn trực tiếp** ở những nơi hỗ trợ đọc.
4. **Bối cảnh ngắn:** denominator, định nghĩa và caveat.
5. Phần **chi tiết phụ** nếu người đọc muốn tra cứu, không chen vào vùng chính.

Nếu hai biểu đồ cùng nói một điều, hãy giữ biểu đồ dễ đọc hơn và chuyển biểu đồ còn lại thành bảng phụ hoặc phụ lục.

## 15. Tối giản nhãn: nói ít hơn nhưng đúng hơn

Giả sử biểu đồ đường có hai chuỗi sáu tuần: tổng **12 điểm**. Có thể chọn:

- **Nhãn trực tiếp tên kênh ở cuối đường**, tránh người đọc liên tục dò legend.
- Chỉ gắn **hai mốc W1/W6** hoặc gắn thêm điểm thay đổi đáng chú ý nếu cần.
- Giữ tick mỗi tuần trên x nếu đủ chỗ; trên mobile có thể hiển thị W1, W3, W6.
- Lưới ngang **nhạt và thưa** tại các mức có ý nghĩa, ví dụ 0, 10, 20, 30%.
- Không vừa gắn mọi số vào điểm, vừa lặp y hệt số trong legend, title và callout.

### 15.1. Chú thích phải xác định sự kiện, không gán nguyên nhân tùy tiện

**Sai:** “W6 tăng vì chiến dịch Paid hoạt động tốt” nếu dữ liệu chỉ chứa tuần, kênh và số liên hệ.

**Đúng hơn:** “Organic W6 đạt 24%, tăng 4 điểm phần trăm so W1; cần kiểm tra thay đổi traffic, phân khúc và tracking trước khi giải thích nguyên nhân.”

Một ghi chú có giá trị thường phân biệt **quan sát**, **giả thuyết** và **bước phân tích tiếp theo**.

## 16. Màu sắc phải mang nghĩa

Với hai kênh, dùng **hai màu phân biệt đủ tương phản** và **nhất quán** qua tất cả biểu đồ. Màu có thể biểu diễn category, mức cảnh báo hoặc so sánh với mục tiêu; không nên dùng mười màu chỉ vì có mười điểm.

Một số nguyên tắc:

- **Giữ màu của Organic không đổi** giữa line, bar, dot plot và dashboard.
- Đừng chỉ dựa màu đỏ/lục để phân biệt “xấu/tốt”; thêm nhãn, dạng đường hoặc ký hiệu.
- Chọn bảng màu **phù hợp cho người có khó khăn phân biệt màu**, kiểm tra trên nền sáng/tối và khi in đen trắng.
- Dùng màu nổi bật **có mục đích**: đánh dấu kênh cần quyết định; phần còn lại trung tính.
- Kiểm tra độ tương phản của chữ nhỏ và marker so với nền.
- Khi màu biểu diễn số liên tục, dùng **thang màu tuần tự**; khi biểu diễn hai phía một mốc quan trọng, cân nhắc **thang phân kỳ với tâm có nghĩa**.

### 16.1. Đừng dùng màu để bù cho thiếu nhãn

“Đường xanh tăng” là mô tả khó hiểu nếu màu không có legend hoặc khi bản in mất màu. Viết “**Organic** tăng từ 20% lên 24%” và đặt nhãn trực tiếp khiến biểu đồ bền vững hơn trên nhiều môi trường hiển thị.

## 17. Small multiples và tính so sánh giữa các panel

Khi có quá nhiều đường — ví dụ 8 kênh × 6 tuần — một biểu đồ đơn dễ thành “mớ mì” (*spaghetti plot*). **Small multiples** chia thành nhiều biểu đồ nhỏ, mỗi biểu đồ cùng cấu trúc:

| Quyết định thiết kế | Khuyến nghị |
| --- | --- |
| Cùng metric | Giữ cùng đơn vị `%`, cùng định nghĩa outcome |
| Cùng thời gian | Giữ W1–W6 và mốc x tương ứng |
| Cùng mục đích so **mức** | Giữ **cùng miền y** giữa các panel |
| Tên panel | Ghi kênh/phân khúc trực tiếp, rõ và ngắn |
| Đường tham chiếu | Dùng chung mốc nếu các panel so với cùng mục tiêu |
| Phân khúc có ít người | Ghi `n` và bất định, không cho đồ thị nhỏ gợi sự chắc chắn giả |

Trong bộ học tập chỉ có **Organic và Paid**, một biểu đồ đường với hai chuỗi vẫn dễ đọc. Small multiples là lựa chọn thay thế khi cần nhấn mạnh **mẫu hình riêng từng kênh** hoặc số chuỗi quá nhiều.

### 17.1. Khi không nên giữ cùng miền y?

Nếu một panel đo **số người** và panel kia đo **tỷ lệ**, hai đại lượng khác đơn vị nên có trục y riêng; nhưng **đừng so trực tiếp độ dốc** như thể chúng cùng thang. Mục tiêu “so mức tỷ lệ giữa hai kênh” khác với mục tiêu “xem mỗi kênh thay đổi theo thời gian”, nên thang đo có thể được chọn phù hợp và công khai.

## 18. Bối cảnh, uncertainty và giới hạn suy luận

Một biểu đồ tỷ lệ chính xác về hình học vẫn có thể gây hiểu nhầm nếu người đọc tưởng từng điểm là **chân lý đã biết chính xác**.

Ví dụ W6:

- Organic có **300/1.250 = 24,0%**.
- Paid có **260/1.300 = 20,0%**.
- Chênh quan sát **+4,0 điểm phần trăm**.

Nếu coi hai mẫu trong cùng tuần **độc lập** và outcome nhị phân, sai số chuẩn gần đúng (Wald không gộp) của chênh:

\[
SE_{\Delta}
=\sqrt{\frac{0{,}24(0{,}76)}{1250}
+\frac{0{,}20(0{,}80)}{1300}}
\approx0{,}01640.
\]

Khoảng Wald hai phía 95% minh họa:

\[
\widehat\Delta\pm1{,}96SE_{\Delta}
\approx0{,}04\pm0{,}03215
\approx[0{,}00785;\ 0{,}07215],
\]

tức gần đúng **+0,79 đến +7,21 điểm phần trăm**.

**Cảnh báo về phạm vi:** con số này là **khoảng mô tả lấy mẫu theo các giả định vừa nêu**, không phải khoảng cho **tác động nhân quả của Organic so với Paid**. Hai kênh không được randomize trong ví dụ. Nếu tỷ lệ chỉ mô tả toàn bộ người trong một quần thể cố định của tuần, việc dùng CI suy rộng còn phụ thuộc mô hình phát sinh dữ liệu/đích suy luận. Nếu người lặp qua các tuần hoặc có cụm, phân tích xu hướng giữa tuần cần điều chỉnh phụ thuộc.

### 18.1. Hiển thị uncertainty thế nào cho đúng?

- Với **ước lượng điểm trong cùng tuần**, có thể dùng **dot plot có interval** khi mục đích là so tỷ lệ và độ bất định.
- Với **xu hướng theo tuần**, có thể vẽ **dải bất định** nếu công thức có cơ sở; không được vẽ “95% CI” từ một công thức không phù hợp với grain hoặc phụ thuộc.
- Khi **n quá nhỏ** hoặc outcome hiếm, nên xem **Wilson interval, exact interval, bootstrap phù hợp** hoặc suy luận được thiết kế đúng; Wald đôi khi có độ phủ kém.
- Không dùng phần tô màu mờ dưới đường chỉ để trang trí khiến người xem nhầm là CI.
- Ghi **khoảng tin cậy, đơn vị và cách tính** ở chú giải hoặc metadata.

### 18.2. Visualization không phải bằng chứng quan hệ nhân quả

Ngay cả nếu hai đường gần như song song, không có nghĩa hai kênh có “cùng tác động”; nếu Organic cao hơn Paid trong cả sáu tuần, không có nghĩa chuyển ngân sách sang Organic sẽ giữ nguyên mức 24%. Việc ra quyết định kênh cần xem **quần thể, attribution, chi phí, capacity, xu hướng và một thiết kế nhận dạng nhân quả nếu hỏi tác động của việc đổi chính sách**.

## 19. Ma trận chọn biểu đồ theo câu hỏi

Hãy chọn biểu đồ dựa vào **quan hệ cần đọc** và **đại lượng có thực trong dữ liệu**, không dựa vào công cụ nào có hiệu ứng bắt mắt nhất.

| Câu hỏi | Hình phù hợp | Hình dễ gây hiểu nhầm | Ghi chú thiết kế |
| --- | --- | --- | --- |
| Tỷ lệ Organic thay đổi qua sáu tuần ra sao? | **Line 2D** | Bar 3D xếp sâu | Trục thời gian đúng thứ tự, đơn vị %, ghi W1/W6 |
| Organic so Paid tại W6 thế nào? | **Bar 2D từ 0** hoặc **dot plot** | Cột 3D với góc phối cảnh | Hiệu số **4 điểm phần trăm**, không viết 4% tương đối |
| Hai kênh khác nhau thế nào qua thời gian? | **Hai line 2D** hoặc **small multiples** chung scale | Hai trục y tùy ý | Hai kênh cùng đơn vị %, không cần dual axis |
| Tỷ trọng bốn nguồn hỗ trợ? | **Bar 2D sắp giảm dần**, đôi khi 100% stacked | **3D pie** và lát nổ | Tổng phải bằng 100%, thứ tự/nhãn rõ |
| Số người và tỷ lệ cùng tăng không? | **Hai panel cùng trục x** hoặc scatter có đơn vị | Dual-axis với hai đường giao nhau | Correlation không tự là causal |
| Tỷ lệ có đủ chính xác để quyết định? | **Point + interval** và n | Chỉ màu đậm/nhạt không ghi n | CI đúng mô hình và mục tiêu |
| So nhiều thị trường trên các tuần? | **Small multiples** với miền trục thống nhất | 12 đường chồng lên nhau | Giảm legend, tăng trực tiếp tên panel |
| Phân bố thời gian xử lý kiểm duyệt? | **Histogram, boxplot, ECDF** | Pie 3D | Chọn bin, n, outlier, không chỉ mean |
| So hai biến định lượng? | **Scatter plot** có nhãn trục | 3D surface khi không có chiều thứ ba | Xem ngoại lệ, confounding và mẫu |
| So giá trị lệch nhau nhiều bậc lớn? | Dot/line với **log axis** khi có lý do | Tự cắt gốc / bubble quá cỡ | Ghi rõ log và kiểm tra giá trị 0/âm |

### 19.1. Tại sao line chart tốt hơn grouped bar cho xu hướng?

Với 6 tuần × 2 kênh có 12 tỷ lệ, line chart 2D tận dụng **trục x có thứ tự**, giúp nhìn xu hướng hai kênh. Grouped bar cũng có thể đúng nếu cần so **từng cặp tuần**; nhưng 12 cột và nhãn tuần–kênh dễ làm hình chật. Quyết định nên dựa trên câu hỏi:

- **Hỏi xu hướng:** line.
- **Hỏi mức ở W6:** hai bar hoặc hai điểm.
- **Hỏi số người chuyển đổi theo tuần:** bar/line của **count**, không gắn sai nhãn tỷ lệ.

Một dashboard có thể dùng cả line cho xu hướng và **thẻ số W6**; không cần thêm bar 3D chỉ để đa dạng hình thức.

## 20. Ví dụ “trước và sau” khi sửa một báo cáo gây hiểu nhầm

Tưởng tượng một slide báo cáo:

> **Trước:** “Organic tăng vượt trội!” với **hai khối 3D W1/W6**, trục tung bị cắt từ 19% đến 25%, đổ bóng và nhãn màu nổi, không ghi cỡ mẫu. Một người xem thoáng qua có thể tưởng tỷ lệ chuyển đổi **tăng gấp nhiều lần**.

> **Sau:** “Organic tăng từ 20% lên 24% trong sáu tuần (**+4 điểm phần trăm; +20% tương đối**)”. Hình là **line 2D** W1–W6 với thang trục rõ, kênh Organic/Paid có nhãn trực tiếp, kèm bảng W1/W6 và `n`. Phần chú thích nói rõ **dữ liệu mô tả, chưa xác định nguyên nhân**.

| Thành phần | Trước | Sau |
| --- | --- | --- |
| Tiêu đề | “Kết quả tuyệt vời” | “Organic 20%→24% (+4 điểm phần trăm), W1–W6” |
| Hình học | Khối 3D với phối cảnh | Line/dot 2D, không phối cảnh |
| Trục y | Cắt ở 19%, không giải thích | 0–30% hoặc 15–26% **nếu line có nhãn/cảnh báo rõ** |
| Mẫu số | Không có | W1 **200/1.000**, W6 **300/1.250** |
| Màu | Mỗi cột một gradient | Hai màu nhất quán cho hai kênh, có dạng đường |
| Trang trí | Shadow, khung, lưới dày | Lưới ngang thưa, chữ dễ đọc |
| Diễn giải | “Tăng nhờ UX” | “Tăng quan sát; cần kiểm tra nguyên nhân riêng” |
| Kết quả | Khó tái lập bằng số | Người đọc kiểm tra được tỷ lệ và chênh lệch |

**Nguyên tắc kiểm toán:** nếu xóa 3D, shadow, nhiều màu và hình vẫn truyền tải **đúng mức, đúng xu hướng**, thì những yếu tố bị xóa phần lớn là **nhiễu thị giác**.

## 21. Python/pandas: tạo và đối soát dữ liệu trước khi vẽ

Mã sau **tự chứa**, dựng **12 dòng tuần–kênh** từ bảng ở mục 3. Phần code ví dụ cho người học chạy trong môi trường của mình; nội dung bài không khẳng định đã chạy mã trên dữ liệu thực.

~~~python
import numpy as np
import pandas as pd

WEEKS = ["W1", "W2", "W3", "W4", "W5", "W6"]
CHANNEL_DATA = {
    "Organic": {
        "users": [1000, 1050, 1100, 1150, 1200, 1250],
        "valid_contacts": [200, 210, 231, 253, 264, 300],
    },
    "Paid": {
        "users": [800, 900, 1000, 1100, 1200, 1300],
        "valid_contacts": [144, 171, 190, 209, 240, 260],
    },
}

rows = []
for channel, series in CHANNEL_DATA.items():
    for week_index, week in enumerate(WEEKS):
        rows.append({
            "week": week,
            "week_index": week_index + 1,
            "channel": channel,
            "users": series["users"][week_index],
            "valid_contacts": series["valid_contacts"][week_index],
        })

data = pd.DataFrame(rows)
data["conversion_rate"] = (
    data["valid_contacts"] / data["users"]
)
data["conversion_pct"] = 100 * data["conversion_rate"]

# 1) Một dòng mỗi (week, channel), đúng tất cả 12 ô.
assert len(data) == 12
assert data[["week", "channel"]].drop_duplicates().shape[0] == 12
assert data["week"].isin(WEEKS).all()
assert set(data["channel"]) == {"Organic", "Paid"}
assert data["users"].gt(0).all()
assert data["valid_contacts"].ge(0).all()
assert (data["valid_contacts"] <= data["users"]).all()
assert data["conversion_rate"].between(0, 1).all()

# 2) Đối soát từng kênh trước khi trực quan hóa.
totals = data.groupby("channel").agg(
    users=("users", "sum"),
    valid_contacts=("valid_contacts", "sum")
)
totals["overall_rate"] = (
    totals["valid_contacts"] / totals["users"]
)
assert totals.loc["Organic", "users"] == 6750
assert totals.loc["Organic", "valid_contacts"] == 1458
assert totals.loc["Paid", "users"] == 6300
assert totals.loc["Paid", "valid_contacts"] == 1214
assert int(totals["users"].sum()) == 13050
assert int(totals["valid_contacts"].sum()) == 2672
assert np.isclose(totals.loc["Organic", "overall_rate"], 0.216)
assert np.isclose(totals.loc["Paid", "overall_rate"], 1214/6300)

# 3) Không được thay tỷ lệ tổng có trọng số
# bằng trung bình không trọng số của tỷ lệ các tuần.
mean_weekly_organic = data.loc[
    data["channel"] == "Organic", "conversion_rate"
].mean()
assert np.isclose(mean_weekly_organic, 0.215)
assert not np.isclose(
    mean_weekly_organic,
    totals.loc["Organic", "overall_rate"]
)

def value(week, channel, field):
    cell = data.loc[
        (data["week"] == week) & (data["channel"] == channel),
        field,
    ]
    assert len(cell) == 1
    return float(cell.iloc[0])

organic_start = value("W1", "Organic", "conversion_rate")
organic_end = value("W6", "Organic", "conversion_rate")
paid_start = value("W1", "Paid", "conversion_rate")
paid_end = value("W6", "Paid", "conversion_rate")

assert np.isclose(organic_start, 0.20)
assert np.isclose(organic_end, 0.24)
assert np.isclose(paid_start, 0.18)
assert np.isclose(paid_end, 0.20)
assert np.isclose(
    100 * (organic_end - organic_start), 4
)
assert np.isclose(
    (organic_end - organic_start)/organic_start, 0.20
)
assert np.isclose(
    100 * (organic_end - paid_end), 4
)

print("Tổng theo kênh:")
print(totals)
print("\nTỷ lệ từng tuần (%):")
print(data.pivot(index="week", columns="channel",
                 values="conversion_pct"))
~~~

### 21.1. Những lỗi dữ liệu mà biểu đồ đẹp không cứu được

Mã kiểm tra:

- `users > 0` và `0≤valid_contacts≤users`.
- Không trùng cặp `week/channel` sau tổng hợp.
- Kết quả theo tuần đúng đơn vị **người**.
- Phép tổng **tử số/mẫu số** khớp trước khi vẽ.
- Không nhầm **trung bình tỷ lệ theo tuần** với **tỷ lệ gộp toàn kỳ**.

Trong dữ liệu thật, còn phải kiểm tra **nguồn attribution, việc một người xuất hiện nhiều kênh, thay đổi schema, sự kiện tới trễ, ngày chưa đủ theo dõi và phiên bản định nghĩa “liên hệ hợp lệ”**. Một pipeline trực quan hóa chỉ nên đọc **bảng metric đã qua kiểm tra**, không tự suy từ raw event theo một định nghĩa khác.

## 22. Python/matplotlib: line chart 2D đúng câu hỏi xu hướng

Tiếp tục sau mục 21. Ở đây trục y từ **0 tới 30%** để cho thấy mức tương đối của hai kênh; **không** dùng 3D, bóng đổ hoặc trục phụ. Dạng đường và nhãn trực tiếp giúp phân biệt kênh **ngay cả khi không dựa hoàn toàn vào màu**.

~~~python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 5))

line_specs = {
    "Organic": {"linestyle": "-", "marker": "o"},
    "Paid": {"linestyle": "--", "marker": "s"},
}
for channel in ["Organic", "Paid"]:
    subset = (
        data.loc[data["channel"] == channel]
        .sort_values("week_index")
    )
    spec = line_specs[channel]
    ax.plot(
        subset["week_index"],
        subset["conversion_pct"],
        linewidth=2,
        markersize=6,
        linestyle=spec["linestyle"],
        marker=spec["marker"],
    )
    last = subset.iloc[-1]
    ax.text(
        6.15,
        float(last["conversion_pct"]),
        f'{channel}: {last["conversion_pct"]:.0f}%',
        va="center",
    )

ax.set_xticks(range(1, 7), WEEKS)
ax.set_xlim(0.8, 7.6)  # Chừa chỗ cho nhãn cuối đường.
ax.set_ylim(0, 30)
ax.set_yticks([0, 10, 20, 30], ["0%", "10%", "20%", "30%"])
ax.set_xlabel("Tuần liên tiếp")
ax.set_ylabel("Người có ≥1 liên hệ hợp lệ (%)")
ax.set_title(
    "Organic 20% → 24%; Paid 18% → 20% (W1–W6)"
)
ax.grid(axis="y", alpha=0.25)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

fig.tight_layout()
plt.show()
~~~

### 22.1. Vì sao biểu đồ này dễ đọc?

1. **Hai chuỗi cùng một thang %**, cùng miền trục và cùng tuần.
2. **Không có phối cảnh** làm điểm phía sau trông nhỏ hơn.
3. **Trục bắt đầu tại 0**, nên người xem có thể thấy mức tỷ lệ; dù line không bắt buộc 0, đây là một lựa chọn an toàn khi có chỗ.
4. **Nhãn cuối đường** cho biết tên kênh và tỷ lệ mới nhất, giảm tra cứu legend.
5. **Lưới ngang ít** và không có nhãn số trên mọi điểm, giúp thấy xu hướng.
6. Tiêu đề không nói “tăng bùng nổ”, chỉ nêu **các giá trị quan sát**.

Để đọc chênh lệch từng tuần chính xác hơn, người học có thể giữ bảng giá trị như một **bảng phụ**, không cần nhồi tất cả 12 con số lên đường.

### 22.2. Một bản zoom có thể đúng nếu làm rõ

Khi cần xem chi tiết biến động:

~~~python
# Chỉ dùng cho LINE CHART nếu đã làm rõ ý đồ zoom.
# Giữ nhãn y hiện rõ; không chuyển sang bar chart bị cắt gốc.
ax.set_ylim(15, 26)
ax.set_yticks([16, 18, 20, 22, 24, 26],
              ["16%", "18%", "20%", "22%", "24%", "26%"])
ax.set_title(
    "Zoom trục y 15–26% để xem biến động; "
    "Organic tăng 4 điểm phần trăm"
)
fig.canvas.draw_idle()
~~~

Nếu muốn xuất hình zoom, nên **vẽ/cấu hình hình zoom như một phiên bản riêng**, gọi `fig.tight_layout()` và xuất rõ tiêu đề. Không dùng hai phiên bản với hai miền y khác nhau trên một slide mà thiếu nhãn cảnh báo.

## 23. Python: bar đúng baseline và dot plot cho W6

Nếu câu hỏi chỉ là “W6 Organic khác Paid bao nhiêu?”, không cần đưa cả lịch sử sáu tuần vào hình. Hai tỷ lệ W6 là **24%** và **20%**, chênh **+4 điểm phần trăm**.

### 23.1. Bar 2D bắt đầu từ 0

~~~python
import matplotlib.pyplot as plt

w6 = (
    data.loc[data["week"] == "W6"]
    .set_index("channel")
    .reindex(["Organic", "Paid"])
)
assert np.allclose(w6["conversion_pct"].to_numpy(),
                   [24.0, 20.0])

fig, ax = plt.subplots(figsize=(6.5, 4.2))
bars = ax.bar(
    w6.index,
    w6["conversion_pct"],
    width=0.55,
)
for bar, pct in zip(bars, w6["conversion_pct"]):
    ax.text(
        bar.get_x() + bar.get_width()/2,
        bar.get_height() + 0.7,
        f"{pct:.0f}%",
        ha="center",
        va="bottom",
    )
ax.set_ylim(0, 30)  # QUAN TRỌNG: chiều cao bar có baseline 0.
ax.set_ylabel("Người có liên hệ hợp lệ (%)")
ax.set_title("W6: Organic 24%, Paid 20% (+4 điểm phần trăm)")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.tight_layout()
plt.show()
~~~

**Không thay** `ax.set_ylim(0, 30)` bằng `ax.set_ylim(19, 25)` chỉ để cột Organic trông cao gấp nhiều lần Paid. Nếu cần phóng to **chênh lệch nhỏ**, dùng **dot plot có trục công khai** hoặc ghi trực tiếp hiệu số, không đánh lừa bằng độ dài bar.

### 23.2. Dot plot: mã hóa vị trí thay vì chiều cao cột

~~~python
fig, ax = plt.subplots(figsize=(7, 3.3))
channels = ["Organic", "Paid"]
rates = [24.0, 20.0]
ypos = [1, 0]

ax.scatter(rates, ypos, s=100, zorder=3)
for x, y, name in zip(rates, ypos, channels):
    ax.text(x+0.45, y, f"{name}: {x:.0f}%",
            va="center")

ax.set_xlim(0, 30)
ax.set_ylim(-0.6, 1.6)
ax.set_yticks(ypos, channels)
ax.set_xticks([0, 10, 20, 30],
              ["0%", "10%", "20%", "30%"])
ax.set_xlabel("Tỷ lệ người chuyển đổi")
ax.set_title("W6: chênh lệch Organic − Paid = +4 điểm phần trăm")
ax.grid(axis="x", alpha=0.2)
fig.tight_layout()
plt.show()
~~~

Dot plot phù hợp vì người xem so **vị trí trên một trục chung**. Nếu thu hẹp trục x quanh 18–26% cho mục đích phân tích chuyên sâu, phải ghi phạm vi và tránh sử dụng nó để ngụ ý 24% là một bội số lớn của 20%.

## 24. Python: thay 3D pie bằng bar 2D trong ví dụ độc lập

Đây là bộ dữ liệu **100 yêu cầu hỗ trợ** ở mục 6, **không phải** tập 13.050 quan sát người–tuần của ví dụ chuyển đổi.

~~~python
import pandas as pd
import matplotlib.pyplot as plt

support = pd.DataFrame({
    "source": ["Tìm kiếm", "Mạng xã hội",
               "Giới thiệu", "Trực tiếp"],
    "requests": [40, 30, 20, 10],
})
assert support["requests"].sum() == 100
support["share"] = support["requests"]/support["requests"].sum()
support = support.sort_values(
    "requests", ascending=False
).reset_index(drop=True)

fig, ax = plt.subplots(figsize=(8, 4.5))
bars = ax.barh(support["source"], support["requests"])
ax.invert_yaxis()  # Giá trị lớn nhất ở trên.
ax.set_xlim(0, 50)
ax.set_xlabel("Yêu cầu hỗ trợ (số lượng)")
ax.set_title("Tìm kiếm: 40/100 yêu cầu hỗ trợ")
for rect, count in zip(bars, support["requests"]):
    ax.text(
        rect.get_width()+1.0,
        rect.get_y()+rect.get_height()/2,
        f"{count} ({count}%)",
        va="center"
    )
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
fig.tight_layout()
plt.show()
~~~

**Tại sao không pie 3D?** Bốn thanh có cùng baseline 0, được sắp theo giá trị, không bị góc phối cảnh làm thay đổi độ lớn nhìn thấy. Người đọc có thể dễ dàng kiểm tra `40+30+20+10=100` và không nhầm tỷ trọng một lát ở phía trước với một lát ở phía sau.

## 25. Python: hiển thị độ bất định mà không làm hình rối

Với tỷ lệ W6 của hai kênh, có thể thêm một hình **điểm và khoảng tin cậy minh họa**. Đoạn mã sau dùng **Wald interval cho từng tỷ lệ**, chỉ để học cách thể hiện uncertainty. Nó **không phải** CI cho tác động nhân quả và cần đánh giá điều kiện sử dụng khi làm nghiên cứu thật.

~~~python
import numpy as np
import matplotlib.pyplot as plt

current = w6.copy()
current["rate"] = current["valid_contacts"]/current["users"]
current["se_wald"] = np.sqrt(
    current["rate"]*(1-current["rate"])/current["users"]
)
current["ci_low"] = np.maximum(
    0.0, current["rate"]-1.96*current["se_wald"]
)
current["ci_high"] = np.minimum(
    1.0, current["rate"]+1.96*current["se_wald"]
)

point = current["rate"].to_numpy()*100
lower = (
    current["rate"]-current["ci_low"]
).to_numpy()*100
upper = (
    current["ci_high"]-current["rate"]
).to_numpy()*100
ypos = np.array([1, 0])

fig, ax = plt.subplots(figsize=(7, 3.6))
ax.errorbar(
    point,
    ypos,
    xerr=np.vstack([lower, upper]),
    fmt="o",
    capsize=4,
    markersize=7,
)
ax.set_yticks(ypos, ["Organic", "Paid"])
ax.set_xlim(0, 30)
ax.set_ylim(-0.6, 1.6)
ax.set_xlabel("Tỷ lệ chuyển đổi W6 (%)")
ax.set_title("W6: tỷ lệ và Wald CI 95% minh họa")
ax.grid(axis="x", alpha=0.2)
fig.tight_layout()
plt.show()

# Khoảng cho CHÊNH LỆCH, không phải so hai CI chồng lấn.
p_org = 300/1250
p_paid = 260/1300
diff = p_org - p_paid
se_diff = np.sqrt(
    p_org*(1-p_org)/1250 + p_paid*(1-p_paid)/1300
)
ci_diff = (
    diff - 1.96*se_diff,
    diff + 1.96*se_diff,
)
assert np.isclose(diff, 0.04)
assert 0.007 < ci_diff[0] < 0.009
assert 0.071 < ci_diff[1] < 0.073
print("W6 Organic − Paid:", 100*diff, "điểm phần trăm")
print("Wald CI 95% minh họa (điểm phần trăm):",
      tuple(100*x for x in ci_diff))
~~~

**Lưu ý:** hai khoảng tin cậy của từng nhóm **chồng lấn hay không chồng lấn** không phải cách kiểm định đầy đủ cho hiệu số. Nếu mục tiêu là chênh Organic−Paid, hãy **tính và báo trực tiếp interval của hiệu số** cùng giả định phù hợp. Trên đồ thị, hãy chú thích **“Wald CI, giả định người dùng độc lập trong tuần; không nhân quả”**.

## 26. R: làm lại bảng, line chart và bar có trục đúng

Đoạn **base R tự chứa** dưới đây cho cùng dữ liệu **12 tuần–kênh** và cùng phép kiểm tra. Không cần thêm package ngoài R.

~~~r
weeks <- paste0("W", 1:6)
df <- data.frame(
  week = rep(weeks, times = 2),
  week_index = rep(1:6, times = 2),
  channel = rep(c("Organic", "Paid"), each = 6),
  users = c(
    1000L, 1050L, 1100L, 1150L, 1200L, 1250L,
    800L, 900L, 1000L, 1100L, 1200L, 1300L
  ),
  valid_contacts = c(
    200L, 210L, 231L, 253L, 264L, 300L,
    144L, 171L, 190L, 209L, 240L, 260L
  )
)
df$rate <- df$valid_contacts/df$users
stopifnot(
  nrow(df) == 12L,
  !anyDuplicated(df[c("week", "channel")]),
  sum(df$users) == 13050L,
  sum(df$valid_contacts) == 2672L,
  all(df$users > 0),
  all(df$valid_contacts <= df$users)
)

overall <- aggregate(
  cbind(users, valid_contacts) ~ channel,
  data = df,
  FUN = sum
)
overall$rate <- overall$valid_contacts/overall$users
stopifnot(
  isTRUE(all.equal(
    overall$rate[overall$channel == "Organic"], 0.216
  )),
  isTRUE(all.equal(
    overall$rate[overall$channel == "Paid"], 1214/6300
  ))
)
print(overall)

organic <- df[df$channel == "Organic", ]
paid <- df[df$channel == "Paid", ]
stopifnot(
  identical(organic$week, weeks),
  identical(paid$week, weeks),
  isTRUE(all.equal(
    100*(organic$rate[6]-organic$rate[1]), 4
  ))
)

# Vẽ LINE 2D: không có phối cảnh, cùng miền y 0–30%.
plot(
  organic$week_index, 100*organic$rate,
  type = "o", pch = 16, lty = 1, lwd = 2,
  col = "steelblue4",
  xlim = c(1, 7.4), ylim = c(0, 30),
  xaxt = "n",
  xlab = "Tuần liên tiếp",
  ylab = "Người có >=1 liên hệ hợp lệ (%)",
  main = "Organic 20%->24%; Paid 18%->20% (W1-W6)"
)
axis(1, at = 1:6, labels = weeks)
abline(h = c(0, 10, 20, 30), col = "grey85", lty = 3)
lines(
  paid$week_index, 100*paid$rate,
  type = "o", pch = 17, lty = 2, lwd = 2,
  col = "darkorange3"
)
text(6.2, 24, "Organic: 24%",
     adj = 0, col = "steelblue4")
text(6.2, 20, "Paid: 20%",
     adj = 0, col = "darkorange3")

# Khi muốn so MỨC W1 và W6 bằng BAR, bắt đầu từ 0.
w1_w6 <- c(
  "W1" = 100*organic$rate[1],
  "W6" = 100*organic$rate[6]
)
stopifnot(isTRUE(all.equal(unname(w1_w6), c(20, 24))))
mid <- barplot(
  w1_w6,
  ylim = c(0, 30),
  ylab = "Organic conversion (%)",
  main = "W1 20% và W6 24% (+4 điểm phần trăm)",
  col = "steelblue4",
  width = 0.6
)
text(
  x = mid, y = unname(w1_w6)+1,
  labels = paste0(unname(w1_w6), "%")
)

# Cách SAI cho BAR nếu mục tiêu so chiều cao:
# barplot(w1_w6, ylim = c(19, 25))  # KHÔNG dùng.
~~~

### 26.1. Cần làm gì nếu dùng ggplot2?

Nguyên tắc vẫn vậy: với **bar chart**, giữ baseline bằng 0; với **line chart**, dùng `scale_y_continuous()` có ticks/limits rõ; phân biệt `geom_col()` (giá trị đã tổng hợp) và `geom_bar()` (đếm các bản ghi). Một lỗi thường gặp là đưa sẵn `conversion_rate` vào `geom_bar()` mà không hiểu cơ chế đếm, tạo trục y sai đơn vị.

Ví dụ **ggplot2 tùy chọn** nếu đã cài gói:

~~~r
library(ggplot2)

ggplot(
  df,
  aes(x = week_index, y = 100*rate,
      group = channel, color = channel,
      linetype = channel, shape = channel)
) +
  geom_line(linewidth = 0.9) +
  geom_point(size = 2.3) +
  scale_x_continuous(
    breaks = 1:6, labels = weeks
  ) +
  scale_y_continuous(
    limits = c(0, 30),
    breaks = c(0, 10, 20, 30),
    labels = function(x) paste0(x, "%")
  ) +
  labs(
    title = "Tỷ lệ liên hệ theo tuần và kênh",
    x = "Tuần", y = "Người chuyển đổi (%)",
    color = "Kênh", linetype = "Kênh", shape = "Kênh"
  ) +
  theme_minimal(base_size = 12)
~~~

**Chú ý:** `limits=c(0,30)` trong ví dụ chỉ phù hợp vì các tỷ lệ đều dưới 30%; với dữ liệu thật có điểm lớn hơn, hardcode limits có thể làm **mất điểm dữ liệu ngoài miền**. Cần kiểm tra `min/max` trước khi áp trục, ghi rõ nếu lọc outlier bằng một quy tắc đã công bố. Trong `ggplot2`, nếu chỉ muốn zoom mà không bỏ dữ liệu khỏi các phép thống kê, xem `coord_cartesian(ylim=...)` với giải thích thích hợp.

## 27. SQL: tạo đúng tử số/mẫu số trước khi dựng dashboard

Ví dụ giả định dùng **PostgreSQL**, không khẳng định các bảng tồn tại trong hệ thống thực:

- `user_week_cohort(user_id, week_start, channel, eligible)` — mỗi người có **một kênh attribution cho tuần**.
- `contact_events(user_id, event_time, event_valid)` — nhiều sự kiện liên hệ trên mỗi người.
- `user_week_completeness(user_id, week_start, complete, data_as_of)` — trạng thái log của tuần, **một dòng mỗi người–tuần**.

Mục tiêu là một cờ outcome **0/1 mỗi người–tuần**; sau đó tổng hợp về tuần–kênh. Không được dùng `COUNT(event)` như số người chuyển đổi.

~~~sql
-- PostgreSQL, minh họa; cần kiểm tra khóa, timezone,
-- thuộc tính kênh trước tuần và độ trễ log theo thực tế.
WITH cohort AS (
  SELECT
    user_id, week_start, channel
  FROM user_week_cohort
  WHERE eligible = TRUE
    AND channel IN ('Organic', 'Paid')
),
event_flag AS (
  SELECT
    c.user_id, c.week_start,
    MAX(
      CASE
        WHEN e.event_valid = TRUE
          AND e.event_time >= c.week_start
          AND e.event_time < c.week_start + INTERVAL '7 days'
        THEN 1
        ELSE 0
      END
    ) AS observed_converted
  FROM cohort AS c
  LEFT JOIN contact_events AS e
    ON e.user_id = c.user_id
   AND e.event_time >= c.week_start
   AND e.event_time < c.week_start + INTERVAL '7 days'
  GROUP BY c.user_id, c.week_start
),
one_row_per_user_week AS (
  SELECT
    c.user_id,
    c.week_start,
    c.channel,
    CASE
      WHEN q.complete IS TRUE
        AND q.data_as_of IS NOT NULL
        AND q.data_as_of >= c.week_start + INTERVAL '7 days'
      THEN e.observed_converted
      ELSE NULL
    END AS converted
  FROM cohort AS c
  LEFT JOIN event_flag AS e
    ON e.user_id = c.user_id
   AND e.week_start = c.week_start
  LEFT JOIN user_week_completeness AS q
    ON q.user_id = c.user_id
   AND q.week_start = c.week_start
)
SELECT
  week_start, channel,
  COUNT(*) AS n_eligible_users,
  COUNT(converted) AS n_known_outcomes,
  COUNT(*) - COUNT(converted) AS n_unknown,
  SUM(CASE WHEN converted = 1 THEN 1 ELSE 0 END)
    AS n_known_converted,
  CASE
    WHEN COUNT(*) = COUNT(converted) AND COUNT(*) > 0
    THEN SUM(CASE WHEN converted = 1 THEN 1 ELSE 0 END)::numeric
         / COUNT(*)
    ELSE NULL
  END AS conversion_rate_if_complete
FROM one_row_per_user_week
GROUP BY week_start, channel
ORDER BY week_start, channel;
~~~

### 27.1. Các tiền đề quan trọng

- **`cohort` phải có duy nhất cặp `(user_id,week_start)`** nếu mỗi người chỉ thuộc một kênh mỗi tuần; nếu không, một người có thể được đếm đôi. Cần đối soát uniqueness **trước khi chạy query**.
- `user_week_completeness` cũng phải có **một dòng mỗi user/week** hoặc JOIN sẽ nhân số hàng.
- Nếu mục tiêu tính theo **giờ địa phương** và tuần có thay đổi múi giờ/DST, phải định nghĩa rõ tuần bắt đầu và cửa sổ trong hệ thống thời gian thống nhất; SQL `INTERVAL '7 days'` chỉ là mẫu đơn giản.
- `converted=0` chỉ hợp lệ khi **log đã đầy đủ** và không có event trong cửa sổ; `NULL` là **không biết/chưa đủ**, không tự đổi thành 0.
- Trường `conversion_rate_if_complete` cố ý trả **NULL** nếu còn outcome thiếu ở tuần–kênh. Đó là **cơ chế bảo vệ dashboard** khỏi biểu đồ tỷ lệ sai do dùng mẫu số full nhưng tử số còn thiếu.
- Cần chốt quy tắc hủy/contact không hợp lệ, deduplicate event và attribution đa thiết bị.

Đây là mẫu thiết kế **tử số/mẫu số**, không phải truy vấn production. Khi outcome chỉ có ở một số người do **tracking khác nhau theo kênh**, trước hết phải sửa nguồn hoặc có kế hoạch xử lý thiếu dữ liệu; trực quan hóa không sửa được thiên lệch thu thập.

## 28. Một dashboard ít chi tiết nhưng đủ để quyết định

Ví dụ bố cục hợp lý cho người quản lý:

| Vùng | Nội dung | Mục tiêu |
| --- | --- | --- |
| **Tiêu đề 1 dòng** | “Organic tăng 4 điểm phần trăm từ W1→W6; Paid tăng 2 điểm phần trăm” | Người xem biết thông điệp ngay |
| **Biểu đồ chính** | Line 2D với hai kênh, cùng trục y | So xu hướng W1–W6 |
| **Hai thẻ số W6** | Organic **300/1.250=24%**, Paid **260/1.300=20%** | So mức và thấy denominator |
| **Dòng bối cảnh** | “Dữ liệu giả định; outcome có ≥1 liên hệ hợp lệ trong tuần” | Ngăn nhầm metric và nguồn |
| **Một cảnh báo phù hợp** | “Khác kênh không tương đương tác động nhân quả” | Giữ phạm vi suy luận |
| **Phần mở rộng** | Bảng 12 hàng, độ đầy đủ dữ liệu, định nghĩa attribution | Hỗ trợ kiểm toán khi cần |

**Không cần:** 3D pie, bảng màu cầu vồng, một gauge cho mỗi tỷ lệ, bốn KPI trùng nhau, biểu đồ users và conversion đè bằng hai trục y, hoặc một chú giải dài chiếm nửa hình.

### 28.1. Thiết kế cho màn hình nhỏ

- Tiêu đề ngắn, đặt **đơn vị rõ** ngay cạnh con số chính.
- Biểu đồ không buộc người đọc phải dò marker nhỏ bằng con trỏ.
- Khi khoảng ngang hạn chế, giảm số tick **theo quy tắc nhất quán**, không thay khoảng thời gian thật.
- Dùng **nhãn trực tiếp ở cuối đường** thay legend rộng; tránh chồng chữ bằng vị trí nhãn có kiểm soát.
- Cho phép xem bảng số/phần mô tả thay thế nếu người dùng không đọc được đường/hình.
- Không mã hóa hai kênh **chỉ bằng màu**; thêm tên và dạng đường hoặc marker.

### 28.2. Tiêu đề nói kết quả, phụ đề nói điều kiện

**Tiêu đề phù hợp:** “Organic W6 đạt 24% (+4 điểm phần trăm so W1).”

**Phụ đề phù hợp:** “Tỷ lệ người tìm thuê có ≥1 liên hệ hợp lệ trong tuần; dữ liệu học tập 6 tuần, phân loại kênh theo attribution giả định.”

**Không phù hợp:** “Organic mang lại tăng trưởng đột phá nhờ tối ưu chiến dịch!” nếu dữ liệu chỉ mô tả kênh và tỷ lệ.

## 29. Quy trình kiểm toán biểu đồ trước khi công bố

Có thể sử dụng chuỗi quyết định:

~~~mermaid
flowchart TD
    A["Chốt câu hỏi và đại lượng cần đọc"] --> B{"Hình học có đo đúng đại lượng?"}
    B -->|Không| C["Bỏ 3D/diện tích méo; chọn bar, line, dot 2D"]
    B -->|Có| D{"Trục phản ánh đúng giá trị?"}
    C --> D
    D -->|Không| E["Kiểm tra zero baseline, scales, thời gian, đơn vị"]
    D -->|Có| F{"Có nhiễu thị giác không?"}
    E --> F
    F -->|Có| G["Giảm màu, lưới, hiệu ứng và nhãn lặp"]
    F -->|Không| H{"Tử số, mẫu số, n và missing đã đúng?"}
    G --> H
    H -->|Không| I["Trở lại nguồn dữ liệu và metric contract"]
    H -->|Có| J["Kiểm tra bất định, khả năng đọc và giới hạn diễn giải"]
    I --> A
    J --> K["Xuất bản biểu đồ và câu kết luận có thể kiểm chứng"]
~~~

### 29.1. Bảy câu hỏi rà soát nhanh

1. **Thông điệp:** biểu đồ giúp trả lời câu hỏi nào trong một câu?
2. **Đại lượng:** giá trị là người, lượt, tiền, %, điểm phần trăm hay chỉ số chuẩn hóa?
3. **Hình học:** người xem đọc chiều dài/vị trí/diện tích có tỷ lệ đúng với dữ liệu không?
4. **Trục:** có cắt baseline bar, thay đổi giới hạn giữa panel hoặc đảo chiều mà không giải thích không?
5. **Dữ liệu:** mẫu số, missing, trùng user, đơn vị thời gian và tổng có được kiểm chứng không?
6. **Nhiễu:** có thể bỏ 3D/đổ bóng/nhãn lặp mà vẫn giữ thông tin cần thiết không?
7. **Diễn giải:** tiêu đề có phóng đại, gán nguyên nhân hoặc ngầm khẳng định sự chắc chắn hơn dữ liệu không?

## 30. Cách viết kết luận mà hình và chữ không mâu thuẫn

Một kết luận tốt cho bộ dữ liệu sáu tuần:

> “Trong dữ liệu học tập sáu tuần, tỷ lệ người tìm thuê có ít nhất một yêu cầu liên hệ hợp lệ ở **Organic** tăng từ **20% (200/1.000) tại W1** lên **24% (300/1.250) tại W6**, tương đương **+4 điểm phần trăm**. Ở **Paid**, tỷ lệ tăng từ **18% (144/800)** lên **20% (260/1.300)**, tương đương **+2 điểm phần trăm**. Biểu đồ đường 2D với cùng trục phần trăm thể hiện xu hướng quan sát, không cần góc 3D hay baseline cắt để tạo ấn tượng tăng trưởng. Đây là khác biệt mô tả giữa hai kênh; cần xem attribution, thành phần người dùng, chi phí và biến động tracking trước khi đưa ra quyết định phân bổ ngân sách hoặc kết luận nhân quả.”

Đoạn viết này có bốn đặc điểm:

- **Số liệu đọc lại được** từ bảng.
- **Thang đo đúng:** phần trăm tỷ lệ và điểm phần trăm thay đổi.
- **Không phóng đại:** không gọi tăng 4 điểm phần trăm là tăng “năm lần”.
- **Đúng phạm vi:** chưa nói kênh nào gây hiệu quả cao hơn.

### 30.1. Một phiên bản ngắn cho người quản lý

> “Organic W6 đạt **24%**, tăng **4 điểm phần trăm** so W1; Paid đạt **20%**, tăng **2 điểm phần trăm**. Đây là xu hướng mô tả theo người dùng; chưa đủ bằng chứng để quy thay đổi cho kênh hay chiến dịch.”

Ngắn không có nghĩa mơ hồ: các con số, đơn vị và giới hạn quan trọng vẫn còn.

## 31. Các lỗi thường gặp

| Lỗi | Vì sao dễ gây hiểu nhầm | Cách sửa |
| --- | --- | --- |
| Dùng **3D bar** cho hai kênh × sáu tuần | Phối cảnh che cột và méo chiều cao | Line/bar 2D, cùng trục rõ |
| Dùng **3D pie** cho bốn nguồn hỗ trợ | Mặt trước/phía sau có diện tích nhìn khác | Bar 2D hoặc 100% stacked |
| Cắt trục **bar 19–25%** để so 20 với 24 | Cột trông 5× thay vì giá trị 1,2× | Bar từ 0 hoặc dot plot |
| Bắt mọi line chart từ 0 mà không xét mục tiêu | Có thể che biến động nhỏ cần phân tích | Zoom line có nhãn và bối cảnh khi phù hợp |
| Zoom line 19–25% nhưng không ghi miền y | Người xem tưởng thay đổi rất lớn | Hiện tick, ghi zoom và thay đổi điểm phần trăm |
| Dùng hai panel khác thang rồi so độ dốc | Độ dốc thị giác không so được | Chung y cho cùng metric/mục tiêu so |
| Hai trục y không rõ đơn vị | Đường giao nhau do tùy chọn scale | Hai panel hoặc scatter phù hợp |
| Nối các mốc thời gian không đều như thể đều | Độ dốc theo thời gian sai | Trục thời gian thật, giữ missing |
| Dùng log axis nhưng ghi như linear | Sai cách đọc khoảng cách | Ghi log và tick là giá trị gốc |
| Dùng bubble với bán kính ∝ giá trị | Diện tích phóng đại bậc hai | Mã hóa diện tích đúng hoặc dùng dot/bar |
| Mỗi điểm một màu | Màu không mang thông tin, khó tìm trọng tâm | Màu theo kênh nhất quán |
| Dựa vào đỏ/lục duy nhất | Người không phân biệt màu khó đọc | Thêm tên, dạng đường/marker |
| Tất cả điểm đều có label trùng với bảng | Chồng chữ, quá tải | Nhãn trực tiếp mốc quan trọng; bảng phụ |
| Không ghi `n`, chỉ ghi % | 2/10 trông chắc bằng 2.000/10.000 | Ghi mẫu số, interval khi cần |
| Trung bình tỷ lệ tuần thay tỷ lệ gộp | Mỗi tuần có trọng số người khác | `sum(contacts)/sum(users)` |
| Đếm số contact event làm số người chuyển đổi | Sai grain và mẫu số | Một cờ chuyển đổi/người |
| Coi missing log là 0 | Tạo đáy giả và làm lệch tỷ lệ | Giữ UNKNOWN/PENDING và QA |
| Tiêu đề gắn nguyên nhân không có thiết kế | Correlation bị đọc thành causation | Tách quan sát khỏi giả thuyết nhân quả |
| Chỉ lưu ảnh, không lưu mã/nguồn | Không thể kiểm toán hoặc tái tạo | Lưu metric contract, snapshot, code version |
| Làm sạch UI bằng cách bỏ mọi trục/chú thích | Hình đẹp nhưng không còn định lượng | Giữ những thông tin cần kiểm chứng |

## 32. Bài tập thực hành

Dùng bộ dữ liệu **sáu tuần Organic/Paid** ở mục 3, trừ khi đề nêu rõ **bộ dữ liệu hỗ trợ 100 yêu cầu độc lập** ở mục 6. Hãy thử trả lời trước khi mở đáp án.

### Bài 1 — Kiểm tra tỷ lệ

Hãy tính tỷ lệ Organic W3, Paid W4 và Organic W6 từ số người và số người có liên hệ. Hai tỷ lệ nào bằng nhau trong ba giá trị ấy?

### Bài 2 — Điểm phần trăm và tăng tương đối

Organic từ **20% ở W1** lên **24% ở W6**. Tính hiệu số điểm phần trăm và mức tăng tương đối. Câu “Organic tăng 4%” có đủ chính xác không?

### Bài 3 — Bar bị cắt trục

Một người vẽ hai cột Organic W1/W6 trên miền y **19–25%**. Tính chiều cao thị giác từ đáy của mỗi cột và tỷ số hai chiều cao. Đối chiếu với tỷ số giá trị thật.

### Bài 4 — Quy tắc trục cho line

Một line chart y **15–26%** có thể chấp nhận được không? Nêu **ba điều kiện** giúp người đọc không bị hiểu nhầm; trong trường hợp nào nên đặt cùng miền trục cho Organic và Paid?

### Bài 5 — Tổng hợp đúng mẫu số

Tính tỷ lệ Organic gộp cả sáu tuần từ tổng **1.458/6.750**. So với **trung bình số học** của sáu tỷ lệ Organic. Tại sao hai số khác nhau?

### Bài 6 — 3D pie và mục tiêu so sánh

Bộ dữ liệu hỗ trợ **độc lập** gồm 40, 30, 20, 10 yêu cầu theo bốn nguồn. Vì sao pie 3D không lý tưởng? Hãy chọn một hình thay thế và ghi hai yêu cầu về nhãn/trục.

### Bài 7 — Dual axis

Một dashboard vẽ số người Organic W1–W6 trên y trái và conversion Organic trên y phải; người thiết kế chỉnh trục cho hai đường cắt nhau tại W4. Giao điểm ấy có chứng minh số người làm conversion tăng không? Đề xuất một bố cục khác.

### Bài 8 — Missing và time axis

Giả sử trong **một tình huống độc lập**, tuần Paid W4 bị mất log. Có được điền Paid W4=0% để đường liên tục không? Cần ghi trạng thái nào và biểu đồ phải thể hiện ra sao?

### Bài 9 — So sánh nhóm có n khác nhau

Hai nhóm đều có tỷ lệ 20%: nhóm nhỏ **2/10 người**, nhóm lớn **2.000/10.000 người**. Vì sao không nên đặt hai điểm giống nhau rồi tự kết luận mức chắc chắn bằng nhau?

### Bài 10 — Bubble chart

Hai nguồn có giá trị 10 và 40. Nếu dùng **bán kính** vòng tròn tỷ lệ với giá trị, tỷ lệ **diện tích** của vòng tròn lớn/nhỏ là bao nhiêu? Tỷ lệ diện tích đúng nếu muốn mã hóa giá trị là bao nhiêu?

### Bài 11 — Small multiples

Cần so xu hướng conversion ở **8 kênh × 6 tuần**. Hãy nêu khi nào nên dùng small multiples, **ba quy tắc để các panel so được với nhau**, và một giới hạn khi mọi panel chỉ có n rất nhỏ.

### Bài 12 — Chọn hình cho W6

Với Organic W6=**300/1.250=24%** và Paid W6=**260/1.300=20%**, hãy chọn hình để so hai kênh. Nêu cách trình bày hiệu số, đơn vị, mẫu số và vì sao không dùng 3D bar.

### Bài 13 — Độ bất định

Với chênh W6 **+4 điểm phần trăm** và `SE≈0,01640` trên thang xác suất, tính Wald CI 95% gần đúng theo điểm phần trăm. Khoảng đó có là CI của **tác động nhân quả khi chuyển người từ Paid sang Organic** không?

### Bài 14 — Thiết kế lại dashboard

Một dashboard có 3D pie, hai trục y, 12 nhãn tỷ lệ trên điểm, nền gradient và tiêu đề “Paid gây chuyển đổi thấp”. Hãy viết **năm thay đổi ưu tiên** để biến nó thành một báo cáo có thể kiểm toán mà vẫn giữ được thông tin quan trọng.

### Bài 15 — Viết kết luận không phóng đại

Viết 3–5 câu tóm tắt mức Organic/Paid ở W1/W6, hiệu số đúng đơn vị và giới hạn suy luận. Không sử dụng từ “gây ra” hoặc “nhờ” nếu chưa có thiết kế nhân quả.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1:** Organic W3 `231/1100=21\%`; Paid W4 `209/1100=19\%`; Organic W6 `300/1250=24\%`. Trong ba tỷ lệ ấy **không có hai tỷ lệ bằng nhau**. Các mốc được chọn để buộc người học kiểm tra số, không suy theo hình vẽ.

**Bài 2:** `24\%-20\%=+4` **điểm phần trăm**; tăng tương đối `(24-20)/20=20\%`. “Tăng 4%” mơ hồ và có thể sai nếu người đọc hiểu là tăng tương đối 4%; phải ghi rõ **+4 điểm phần trăm**.

**Bài 3:** Trên trục 19–25%, chiều cao cột W1 `20-19=1` đơn vị vẽ, W6 `24-19=5`, tỷ số **5 lần**; tỷ số dữ liệu thật `24/20=1,2 lần`. Cắt gốc làm độ dài cột phóng đại ấn tượng về chênh lệch.

**Bài 4:** Có thể chấp nhận cho **line chart** khi **(1)** nhãn trục y và ticks hiện rõ, **(2)** ghi rằng trục đã zoom để xem biến động và nhắc hiệu số chỉ là +4 điểm phần trăm, **(3)** không dùng độ dốc phóng đại để kết luận tăng đột biến. Khi so **mức hoặc biên độ Organic/Paid giữa các panel**, nên dùng cùng miền y.

**Bài 5:** Tỷ lệ gộp `1458/6750=0,216=21,6\%`. Trung bình không trọng số `(20+20+21+22+22+24)/6=21,5\%`. Khác vì số người mỗi tuần **không giống nhau**; tỷ lệ gộp trọng số theo `users`.

**Bài 6:** Pie 3D có phối cảnh, lát phía trước dễ trông lớn và khó so tỷ lệ. Chọn **bar ngang 2D bắt đầu từ 0**, sắp 40/30/20/10 giảm dần, ghi **số yêu cầu** và **tỷ trọng trên tổng 100**. Có thể dùng 100% stacked khi mục đích là toàn bộ cơ cấu, nhưng bar dễ so chính xác hơn.

**Bài 7:** **Không.** Giao điểm của số người và % trên hai trục y phụ thuộc cách chọn miền trục và đơn vị, không có nghĩa causal. Dùng **hai panel chung trục tuần**, trên là users, dưới là conversion %, hoặc scatter có nhãn khi câu hỏi là quan hệ giữa hai biến.

**Bài 8:** **Không** điền 0 nếu log mất. Cần gắn **UNKNOWN/NA**, biểu diễn khoảng trống hoặc ghi “Thiếu dữ liệu W4”; nếu có nội suy phải giải thích phương pháp và không để người đọc tưởng là đo được.

**Bài 9:** Cùng 20% nhưng một ước lượng dựa trên **10 người**, ước lượng kia dựa trên **10.000 người**. Độ bất định theo mô hình lấy mẫu thường khác đáng kể; ghi `n`, CI thích hợp, không coi hai tỷ lệ chắc chắn ngang nhau.

**Bài 10:** Tỷ số bán kính `40/10=4`; diện tích tăng theo **bình phương**, nên tỷ số diện tích **16 lần**. Nếu muốn diện tích mã hóa giá trị, tỷ lệ diện tích phải **4 lần**, nên bán kính chỉ tăng `\sqrt{4}=2` lần. Với mục đích so chính xác, dùng bar/dot sẽ đơn giản hơn.

**Bài 11:** Small multiples tốt khi 8 đường trong một hình gây quá tải. Để so được: **(1)** cùng metric và đơn vị, **(2)** cùng trục thời gian/độ dài kỳ, **(3)** cùng miền y khi so mức/biên độ, cùng định nghĩa denominator và ký hiệu. Nếu n nhỏ, cần báo `n`/uncertainty để tránh đọc đường dao động mạnh như xu hướng chắc chắn.

**Bài 12:** Chọn **hai bar ngang/cột 2D bắt đầu từ 0** hoặc **dot plot một trục chung**. Ghi Organic **300/1.250=24%**, Paid **260/1.300=20%**, chênh **+4 điểm phần trăm**. Tránh 3D bar vì phối cảnh làm khó so đúng vị trí/độ dài.

**Bài 13:** `CI≈0,04\pm1,96×0,01640=[0,00786;0,07214]`, tương đương **+0,79 đến +7,21 điểm phần trăm**. Đây là interval minh họa dưới giả định thống kê về mẫu độc lập và outcome nhị phân; **không** là CI nhân quả cho việc chuyển kênh, vì Organic/Paid không được randomize.

**Bài 14:** Một phương án: **(1)** bỏ 3D pie, dùng bar 2D; **(2)** bỏ dual-axis hoặc tách users/rate thành hai panel; **(3)** chỉ nhãn mốc quan trọng và tên kênh, đưa 12 số vào bảng phụ; **(4)** bỏ gradient/đổ bóng, dùng màu nhất quán và lưới thưa; **(5)** sửa tiêu đề thành kết quả mô tả, ghi đơn vị, `n`, định nghĩa tỷ lệ và giới hạn chưa có suy luận nhân quả.

**Bài 15:** Ví dụ: “Trong sáu tuần giả định, Organic tăng từ **20% (200/1.000)** ở W1 lên **24% (300/1.250)** ở W6, tức **+4 điểm phần trăm**. Paid tăng từ **18% (144/800)** lên **20% (260/1.300)**, tức **+2 điểm phần trăm**. Ở W6, Organic cao hơn Paid **4 điểm phần trăm** về tỷ lệ liên hệ hợp lệ quan sát. Cần kiểm tra attribution, cơ cấu người dùng và chất lượng log trước khi rút ra nguyên nhân hoặc quyết định chuyển ngân sách.”

</details>

## 33. Checklist trước khi chia sẻ biểu đồ

- [ ] **Câu hỏi kinh doanh** được viết rõ: so mức, so xu hướng, phân bố hay quan hệ?
- [ ] Chọn **2D** trừ khi chiều không gian thứ ba thật sự chứa thông tin cần thiết.
- [ ] Không dùng **3D pie/3D bar** làm méo độ lớn hoặc che số liệu.
- [ ] Với **bar/column** mã hóa độ dài của giá trị không âm, **baseline bắt đầu 0**.
- [ ] Với **chênh lệch dương/âm**, có **mốc 0 rõ** để so hai phía.
- [ ] Nếu **line chart thu hẹp trục y**, có nhãn/ticks và ghi phạm vi zoom để tránh thổi phồng.
- [ ] Các **small multiples cùng metric** giữ chung scale khi so mức/biên độ.
- [ ] Trục thời gian dùng **khoảng thực**, không nén giãn các ngày bất thường thành khoảng đều.
- [ ] **Missing/UNKNOWN** không tự vẽ thành 0 hoặc nối xu hướng liền mạch.
- [ ] Mọi biểu đồ có **tên trục, đơn vị, nhãn kênh và nguồn/mốc dữ liệu** phù hợp.
- [ ] Không dùng dual-axis để suy giao điểm hoặc độ dốc như một quan hệ chắc chắn.
- [ ] Nếu dùng **log scale**, có nhãn và lý do; không âm thầm loại 0/âm.
- [ ] Không dùng **bán kính bubble tỷ lệ trực tiếp** nếu mục đích là mã hóa diện tích.
- [ ] Màu sắc **ít, có nghĩa, nhất quán**, không chỉ dựa màu để phân biệt nhóm.
- [ ] Đã bỏ **shadow, gradient, khung đậm, lưới dày, nhãn lặp** không phục vụ câu hỏi.
- [ ] Có **nhãn trực tiếp/bảng phụ** để người xem đọc lại số quan trọng.
- [ ] Tỷ lệ có **tử số/mẫu số đúng grain**, `users>0` và `contacts≤users`.
- [ ] Phân biệt **tỷ lệ gộp có trọng số** với trung bình tỷ lệ các kỳ.
- [ ] Số **người duy nhất** không bị nhân thành số event hoặc số phiên.
- [ ] Nếu tỷ lệ dựa trên mẫu, cân nhắc hiển thị **`n` và uncertainty** phù hợp.
- [ ] Tiêu đề nêu **mức/hiệu số đúng đơn vị**, không biến điểm phần trăm thành % tương đối.
- [ ] Không suy **nhân quả** chỉ từ hai đường/cột hoặc chênh giữa kênh.
- [ ] Không chọn khoảng thời gian, vùng trục, bộ lọc chỉ để làm con số trông hấp dẫn.
- [ ] Kiểm tra biểu đồ trên **mobile, bản in, khi mất màu và công cụ đọc màn hình** khi phù hợp.
- [ ] Lưu **metric contract, data_as_of, snapshot, code version và mô tả phương pháp** để tái lập.

## 34. Ghi nhớ

**Biểu đồ tốt phải trung thực về hình học, trục và ngữ nghĩa dữ liệu.** Với số liệu kinh doanh thông thường, **biểu đồ 2D** dễ đọc hơn 3D: bar cho so mức, line cho xu hướng thời gian, dot cho so vị trí, small multiples khi quá nhiều chuỗi. **Không cắt gốc biểu đồ cột** khi chiều dài mã hóa giá trị; với biểu đồ đường, có thể zoom trục y nếu **rõ ràng, nhất quán và không phóng đại câu chuyện**. Tránh dual-axis gây tương quan thị giác giả và giảm mọi yếu tố trang trí không giúp người đọc kiểm tra dữ liệu.

Trong ví dụ nền tảng cho thuê **sáu tuần**, Organic chuyển đổi **20%→24%**, nghĩa là **+4 điểm phần trăm** hoặc **+20% tương đối**, không phải “tăng gấp năm lần”. Bar có baseline **19%** khiến chiều cao nhìn thấy của 24% so với 20% là **5:1**, trong khi tỷ số giá trị thật là **1,2:1**. Chỉ một lựa chọn trục đã có thể bóp méo ấn tượng của người xem. Tỷ lệ tổng Organic phải lấy **1.458/6.750=21,6%**, không tự dùng trung bình số học sáu tuần **21,5%** thay thế.

Trong **DATA_ANALYTICS**, hãy làm theo trình tự **câu hỏi → metric contract và kiểm tra số liệu → chọn hình 2D và trục trung thực → giảm nhiễu → gắn đơn vị/mẫu số/độ bất định → kiểm tra khả năng đọc → báo kết luận đúng phạm vi**. Một trực quan hóa thành công không phải hình gây ấn tượng mạnh nhất, mà là hình khiến người ra quyết định **thấy đúng điều dữ liệu cho phép kết luận và nhận ra điều chưa thể khẳng định**.
