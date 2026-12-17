# Nhận diện selection bias, sampling bias và survivorship bias

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **selection bias** (thiên lệch chọn mẫu/được quan sát), **sampling bias** (thiên lệch do cách lấy mẫu) và **survivorship bias** (thiên lệch sống sót), đồng thời hiểu vì sao ba tên gọi có thể chồng lấn.
2. Xác định **quần thể mục tiêu**, đơn vị quan sát, thời điểm dự báo, nhãn và cơ chế khiến một bản ghi xuất hiện hoặc biến mất khỏi tập dữ liệu.
3. Tính tỷ lệ trên toàn quần thể, tỷ lệ trên mẫu và mức sai lệch qua một ví dụ số thống nhất.
4. Nhận diện các dấu hiệu thiên lệch trong bảng dữ liệu, quy trình thu thập nhãn, train/validation/test và báo cáo đánh giá mô hình.
5. Giải thích cách giảm thiểu bằng lấy mẫu xác suất, thu thập bổ sung, điều chỉnh trọng số và thiết kế đánh giá phù hợp; nêu được **giả định và giới hạn** của từng cách.
6. Tránh kết luận sai từ một tập dữ liệu chỉ bao gồm người dùng tiếp tục hoạt động, phản hồi khảo sát, hoàn thành khóa học hoặc những mẫu dễ gán nhãn.

Bài thuộc chương **Dữ liệu và gán nhãn** của module **AI_MACHINE_LEARNING**. Trong quá trình chuyển bài toán thực tế thành tìm kiếm, suy luận hoặc học máy, chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh các mô hình học máy cổ điển, một câu hỏi quyết định là: **dữ liệu đang có thực sự đại diện cho những trường hợp mà hệ thống sẽ gặp hay không?** Nếu câu trả lời là không, một thuật toán được huấn luyện đúng kỹ thuật vẫn có thể đưa ra dự đoán và kết luận sai trên quần thể mục tiêu.

## 1. Một tình huống mở đầu: tỷ lệ hoàn thành là 80%, 68% hay 56%?

Một nền tảng học tập muốn biết: **“Trong số tất cả 1.000 người đăng ký tại ngày bắt đầu, tỷ lệ hoàn thành khóa học trong 60 ngày là bao nhiêu?”**

Giả sử bộ dữ liệu kiểm kê đầy đủ sau 60 ngày như sau:

| Nhóm xác định tại ngày bắt đầu | Số người đăng ký | Hoàn thành trong 60 ngày | Không hoàn thành | Tỷ lệ hoàn thành |
|---|---:|---:|---:|---:|
| Có hoạt động học trong tuần đầu | 600 | 480 | 120 | 80% |
| Ít hoặc không có hoạt động trong tuần đầu | 400 | 80 | 320 | 20% |
| **Tất cả người đăng ký** | **1.000** | **560** | **440** | **56%** |

Nhóm “có hoạt động trong tuần đầu” được xác định bằng **hành vi xảy ra trong bảy ngày đầu**. Vì vậy, ví dụ này thích hợp để phân tích tỷ lệ hoàn thành sau 60 ngày, nhưng nếu mô hình phải dự đoán **ngay thời điểm đăng ký**, không được sử dụng hoạt động của tuần đầu làm đặc trưng: đó sẽ là **rò rỉ thông tin theo thời gian**, một vấn đề khác.

Từ cùng quần thể trên:

- **Tỷ lệ thật của toàn bộ người đăng ký**: \(560/1000=56\%\).
- Nếu báo cáo chỉ đọc log của **600 người hoạt động tuần đầu**, kết quả là \(480/600=80\%\).
- Nếu chỉ có một **khảo sát tự nguyện gồm 200 người**, trong đó có 160 người hoạt động tuần đầu và 40 người ít hoạt động, với lần lượt 128 và 8 người hoàn thành, tỷ lệ của **người trả lời khảo sát** là \((128+8)/(160+40)=68\%\).

Ba con số đều **đúng với mẫu số đã sử dụng**, nhưng chỉ **56%** trả lời trực tiếp câu hỏi về **tất cả 1.000 người đăng ký**. Hai tỷ lệ còn lại có thể gây hiểu nhầm khi bị gắn nhãn “tỷ lệ hoàn thành của toàn bộ người học”.

Đây là cốt lõi của thiên lệch chọn mẫu: **ai được tính vào dữ liệu có thể làm thay đổi điều ta tưởng rằng đang đo**.

## 2. Định nghĩa đúng đối tượng cần suy luận

Trước khi nói một mẫu là “thiên lệch”, phải xác định **đại lượng mục tiêu** (*estimand*). Một tập dữ liệu không đại diện cho toàn quần thể chưa chắc sai nếu câu hỏi thực sự chỉ nói về nhóm đó.

| Thuật ngữ | Câu hỏi cần ghi rõ | Ví dụ |
|---|---|---|
| **Quần thể mục tiêu** | Kết luận sẽ áp dụng cho ai? | Tất cả người đăng ký trong tháng 10 |
| **Đơn vị phân tích** | Một dòng đại diện cho ai/cái gì? | Một người đăng ký một khóa |
| **Mốc thời gian** | Khi nào xác định đối tượng/đặc trưng? | Ngày đăng ký \(t_0\) |
| **Nhãn/đại lượng đích** | Thế nào được tính là thành công? | Hoàn thành khóa trước \(t_0+60\) ngày |
| **Khung lấy mẫu** | Danh sách nào có thể được đưa vào mẫu? | Sổ ghi đăng ký, không chỉ người đăng nhập |
| **Cơ chế quan sát** | Khi nào dòng/nhãn xuất hiện trong dữ liệu? | Chỉ có log nếu người học quay lại ứng dụng |
| **Mẫu quan sát** | Thực tế những ai được ghi nhận? | Những người trả lời khảo sát |

Ký hiệu:

- \(Y_i\) là kết quả quan tâm của đơn vị \(i\) (ví dụ hoàn thành khóa: 1 hoặc 0).
- \(X_i\) là những thuộc tính có thể quan sát (kênh đăng ký, hành vi trước mốc dự báo, nhóm khóa học...).
- \(S_i=1\) nếu đơn vị được đưa vào **tập dữ liệu đang phân tích**, và \(S_i=0\) nếu không.
- \(\mu_{\mathrm{target}}=E[Y]\) là kỳ vọng/tỷ lệ trên **quần thể mục tiêu**.
- \(\mu_{\mathrm{observed}}=E[Y\mid S=1]\) là kỳ vọng/tỷ lệ của **những đơn vị được quan sát**.

Chênh lệch quan trọng là:

\[
\operatorname{Bias}_{\mathrm{selection}}
=E[Y\mid S=1]-E[Y],
\]

được hiểu ở đây là **sai lệch do chọn quan sát đối với phép ước lượng trung bình/tỷ lệ đích**, không phải định nghĩa duy nhất của mọi dạng selection bias. Trong ví dụ khảo sát, sai lệch là \(0{,}68-0{,}56=0{,}12\), tức **12 điểm phần trăm** (không phải 12% tương đối).

**Lưu ý:** Nếu câu hỏi là “trong số người có hoạt động tuần đầu, có bao nhiêu người hoàn thành?”, thì **80%** là tỷ lệ đúng cho quần thể con đó. Vấn đề xảy ra khi sử dụng kết quả của **quần thể con** để suy ra **toàn bộ người đăng ký** mà không có cơ sở.

## 3. Selection bias: cơ chế được chọn hoặc được quan sát

**Selection bias** là khái niệm rộng chỉ sai lệch nảy sinh khi quy tắc đưa đơn vị vào phân tích tạo ra mối quan hệ khác biệt giữa **mẫu quan sát** và **quần thể cần suy luận**. Việc được quan sát có thể phụ thuộc vào đặc trưng, kết quả, hành vi tương lai hoặc những biến chưa đo được.

### Các cơ chế phổ biến

| Cơ chế | Ví dụ trong nền tảng học tập | Vấn đề |
|---|---|---|
| **Tự chọn tham gia** | Người hài lòng dễ trả lời khảo sát hơn | Phản hồi không đại diện cho người không trả lời |
| **Điều kiện vào hệ thống** | Chỉ xét người dùng ứng dụng di động | Bỏ sót người chỉ học qua website |
| **Điều kiện có nhãn** | Chỉ người làm bài cuối khóa mới có điểm cuối | Nhãn thiếu gắn với mức độ tham gia |
| **Lọc sau khi xảy ra kết quả** | Chỉ phân tích người hoàn thành khóa | Đã chọn mẫu bằng một kết quả quan trọng |
| **Rơi rụng theo thời gian** | Người bỏ học không còn tạo log | Mẫu sống sót thay đổi sau mỗi tuần |
| **Quy tắc nghiệp vụ** | Chỉ người được cố vấn liên hệ có đánh giá can thiệp | Kết quả can thiệp chỉ có ở nhóm được chọn |

Không phải mọi điều kiện lọc đều sai: ví dụ mô hình chỉ phục vụ **người đang hoạt động** có thể chủ đích học từ nhóm đó. Nhưng người thiết kế phải bảo đảm mô tả mục tiêu, train và test đều phản ánh cùng **quần thể sẽ sử dụng**.

### Vì sao selection có thể tạo quan hệ giả?

Xét một sơ đồ nhân quả khái niệm:

~~~mermaid
flowchart LR
    X["X: mức độ hoạt động đầu kỳ"] --> S["S: được ghi nhận trong khảo sát"]
    Y["Y: kết quả hoàn thành"] --> S
~~~

Nếu cả \(X\) lẫn \(Y\) ảnh hưởng đến việc xuất hiện trong mẫu, \(S\) có thể là một **collider** (hai mũi tên cùng hướng vào). Việc chỉ phân tích \(S=1\) có thể tạo ra hoặc làm thay đổi liên hệ thống kê giữa \(X\) và \(Y\), kể cả trong mô hình nhân quả nơi chúng vốn không liên quan.

Sơ đồ này là **một cơ chế có thể xảy ra**, không phải bằng chứng rằng mọi khảo sát đều có quan hệ nhân quả đúng như thế. Để kết luận về dữ liệu thật, cần kiểm tra quy trình chọn mẫu và các giả định phù hợp.

### Khi nào dễ bỏ sót selection bias?

- Dữ liệu bị lọc **trước khi** nhóm học máy được nhận, nên nhóm chỉ nhìn thấy những dòng “sạch”.
- Tập train và test đều được lấy từ **cùng một mẫu bị chọn**; kết quả test có vẻ tốt nhưng chỉ đo đúng trên mẫu đó.
- Người thiết kế chỉ kiểm tra dữ liệu có nhãn, không có bảng ghi lại **tất cả đơn vị đủ điều kiện** và lý do thiếu nhãn.
- Bộ lọc thay đổi theo thời gian: tháng trước chỉ lấy người hoàn thành bài kiểm tra, tháng sau lấy mọi người đăng ký.

## 4. Sampling bias: cách lấy mẫu làm lệch thành phần quan sát

**Sampling bias** nhấn mạnh sai lệch xảy ra do **thiết kế hoặc thực thi việc lấy mẫu** khiến một số nhóm trong quần thể mục tiêu có cơ hội xuất hiện trong dữ liệu cao/thấp không phù hợp với mục tiêu suy luận.

Ví dụ nếu người học hoạt động tuần đầu chiếm **60%** toàn quần thể nhưng chiếm **80%** trong khảo sát, trong khi người ít hoạt động chiếm **40%** ngoài thực tế nhưng chỉ **20%** trong khảo sát:

| Nhóm | Tỷ trọng toàn quần thể | Tỷ trọng mẫu khảo sát | Tỷ lệ hoàn thành trong nhóm |
|---|---:|---:|---:|
| Hoạt động tuần đầu | 60% | 80% | 80% |
| Ít hoạt động tuần đầu | 40% | 20% | 20% |
| **Tổng** | **100%** | **100%** | |

Tỷ lệ 68% được tính theo **tỷ trọng của mẫu**:

\[
\hat p_{\mathrm{survey}}
=0{,}80\times0{,}80
+0{,}20\times0{,}20
=0{,}68.
\]

Trong khi tỷ lệ của toàn quần thể là:

\[
p_{\mathrm{target}}
=0{,}60\times0{,}80
+0{,}40\times0{,}20
=0{,}56.
\]

Mẫu khảo sát trong ví dụ được xây dựng để **tỷ lệ hoàn thành trong từng nhóm giống tỷ lệ của nhóm ở toàn quần thể**. Sai lệch 12 điểm phần trăm ở đây đến từ **tỷ trọng giữa hai nhóm khác nhau**, không phải do ước lượng tỷ lệ nội bộ từng nhóm sai. Dữ liệu thực tế có thể còn có sai lệch *bên trong từng nhóm*.

### Những nguồn sampling bias thường gặp

1. **Coverage bias:** khung lấy mẫu thiếu một phân khúc, ví dụ chỉ dùng thiết bị di động, bỏ người học bằng máy tính.
2. **Convenience sampling:** lấy những người dễ gặp hoặc có log gần nhất, không có cơ chế chọn đại diện cho toàn quần thể.
3. **Self-selection/nonresponse:** người được mời không phản hồi với xác suất giống nhau; sự khác biệt phản hồi có thể liên quan đến kết quả cần đo.
4. **Lấy mẫu theo thời điểm:** chỉ lấy dữ liệu cuối tuần, kỳ thi hoặc thời điểm hệ thống hoạt động bình thường, không bao phủ các giai đoạn khác.
5. **Lấy mẫu theo nhãn:** chủ ý tăng tần suất lớp hiếm để train; điều này có thể hữu ích nếu được thiết kế và hiệu chỉnh đúng, nhưng phân phối của tập train khi đó **khác quần thể thực**.

**Không phải cứ mẫu nhỏ là sampling bias.** Mẫu xác suất nhỏ có thể có **sai số lấy mẫu ngẫu nhiên** lớn nhưng không thiên lệch về mặt kỳ vọng. Ngược lại, một mẫu rất lớn vẫn sai lệch hệ thống nếu chỉ thu được từ một kênh có cơ chế tham gia khác biệt.

## 5. Survivorship bias: chỉ nhìn những người hoặc sự kiện còn lại

**Survivorship bias** là một dạng selection bias xuất hiện khi tập quan sát chỉ còn những đơn vị đã **tồn tại, vượt qua bộ lọc hoặc tiếp tục tham gia** đến một thời điểm, còn nhóm rời khỏi quá trình bị bỏ qua.

Ví dụ trong học tập:

- Chỉ phỏng vấn những người **hoàn thành khóa** để đánh giá mức độ khó của khóa.
- Chỉ phân tích người học còn truy cập hệ thống ở tuần 8 để đánh giá trải nghiệm từ tuần 1.
- Chỉ xem các dự án học tập **được công bố thành công**, bỏ những dự án bị dừng giữa chừng.
- Chỉ dùng người đã có **điểm thi cuối khóa** để khẳng định phương pháp dạy làm tăng điểm cho mọi người đăng ký.

Một quy trình rơi rụng đơn giản:

~~~mermaid
flowchart TD
    A["1.000 người đăng ký ban đầu"] --> B["560 người hoàn thành khóa"]
    A --> C["440 người không hoàn thành"]
    B --> D["Bộ dữ liệu khảo sát chỉ người hoàn thành"]
    C -. "Không có trong bộ khảo sát" .-> E["Nhóm bị loại khỏi phân tích"]
~~~

Nếu chỉ đọc **560 người hoàn thành**, tất cả bản ghi trong mẫu đều mang nhãn hoàn thành = 1. Tính “tỷ lệ hoàn thành = 100%” trên tập đó đúng về số học nhưng **vô nghĩa** nếu muốn ước lượng tỷ lệ hoàn thành của 1.000 người đăng ký.

Một ví dụ tinh tế hơn: báo cáo “người hoàn thành khóa có điểm cuối cao” không chứng minh **mọi người đăng ký** sẽ có điểm cuối cao nếu cùng học khóa ấy. Người không hoàn thành có thể chưa làm bài cuối, nên điểm cuối của họ **không tồn tại hoặc không được ghi nhận** theo định nghĩa hiện tại. Cần định nghĩa lại đại lượng đích và có phương pháp đánh giá phù hợp, thay vì tự gán cho họ điểm bằng 0 hoặc giả định họ giống người hoàn thành.

### Đừng nhầm sống sót với thành công

Trong một sản phẩm, “survivor” có thể là người **còn tạo dữ liệu**, không nhất thiết là người đạt mục tiêu. Người thường xuyên đăng nhập để nhờ trợ giúp vẫn có thể học kém; người học tốt có thể hoàn thành nhanh rồi rời ứng dụng. Vì thế cần nêu rõ **điều kiện sống sót**: còn tài khoản, còn đăng nhập, hoàn thành chương trình, còn có nhãn hay còn được theo dõi.

## 6. Quan hệ giữa ba loại thiên lệch và các khái niệm liên quan

Ba thuật ngữ không tạo thành **ba nhóm loại trừ nhau**. Trong nhiều tài liệu, sampling bias và survivorship bias được xem là các cơ chế cụ thể của **selection bias**; cách sử dụng tên gọi có thể thay đổi theo lĩnh vực.

| Khái niệm | Câu hỏi trọng tâm | Ví dụ |
|---|---|---|
| **Selection bias** | Điều kiện nào quyết định một đơn vị được quan sát/đưa vào phân tích? | Chỉ có nhãn cho người làm bài cuối |
| **Sampling bias** | Cách lấy mẫu có phản ánh tỷ trọng và xác suất được chọn của quần thể đích không? | Nhóm hoạt động chiếm 80% khảo sát nhưng 60% quần thể |
| **Survivorship bias** | Những người rời cuộc/chưa qua mốc tồn tại nào đã bị loại? | Chỉ hỏi người học vẫn học sau 8 tuần |
| **Class imbalance** | Tỷ lệ các lớp trong một tập có lệch nhiều không? | 5% người học thuộc lớp cần hỗ trợ |
| **Data leakage** | Có dùng thông tin không được phép biết tại thời điểm dự báo không? | Dùng điểm thi cuối để dự đoán khả năng hoàn thành trước khi thi |
| **Covariate shift** | Phân phối đầu vào \(P(X)\) khác nhau giữa train và môi trường dùng? | Tập train thiên về desktop, sản phẩm có nhiều mobile |
| **Confounding** | Có biến chung ảnh hưởng cả yếu tố đang xét và kết quả không? | Kinh nghiệm học trước ảnh hưởng cả số giờ học lẫn kết quả |
| **Label noise** | Nhãn có bị ghi sai hoặc không nhất quán không? | Hai hệ thống ghi khác trạng thái hoàn thành |

Một vấn đề có thể gồm nhiều cơ chế cùng lúc: người rời khóa khó được khảo sát (**survivorship**), mẫu khảo sát bị lệch tỷ trọng (**sampling**) và mô hình còn dùng một trường được sinh sau thời điểm quyết định (**leakage**).

**Class imbalance tự nó không đồng nghĩa thiên lệch lấy mẫu.** Nếu chỉ 5% người học thuộc lớp nguy cơ cao trong quần thể thật, mẫu ngẫu nhiên đại diện cũng có thể chỉ có khoảng 5% lớp đó. Chủ động oversample lớp hiếm để huấn luyện có thể là lựa chọn hợp lệ, với điều kiện hiểu rõ thay đổi prior, hiệu chỉnh xác suất khi cần và đánh giá trên tập đại diện cho mục đích triển khai.

## 7. Thiên lệch xuất hiện ở đâu trong pipeline dữ liệu và gán nhãn?

Một pipeline dữ liệu dễ hiểu có thể được biểu diễn:

~~~text
Tất cả đơn vị thuộc quần thể mục tiêu
  → Đủ điều kiện theo định nghĩa nghiệp vụ?
  → Có trong khung lấy mẫu / có sự kiện đăng ký?
  → Có được chọn để thu thập?
  → Có phản hồi / có còn hoạt động?
  → Có nhãn tin cậy tại thời điểm đánh giá?
  → Có vượt qua bộ lọc "dữ liệu sạch"?
  → Train / validation / test
~~~

Mỗi mũi tên là một **điểm chọn lọc** cần được làm rõ. Ví dụ:

| Giai đoạn | Rủi ro | Câu hỏi kiểm tra |
|---|---|---|
| Khung đăng ký | Bỏ người chưa kích hoạt tài khoản | Có bao gồm mọi người đăng ký hợp lệ không? |
| Thu thập sự kiện | Log thiếu khi offline hoặc mất kết nối | Các thiết bị/khung giờ có cùng khả năng ghi nhận không? |
| Gán nhãn | Chỉ người quay lại mới có phản hồi | Nhãn thiếu có liên quan đến kết quả không? |
| Làm sạch | Loại toàn bộ dòng có NaN | Dữ liệu bị loại có đặc điểm gì khác? |
| Tạo đặc trưng | Chỉ tính được đặc trưng cho người hoạt động | Người ít hoạt động có bị mất khỏi tập không? |
| Chia tập | Train/test ngẫu nhiên từ cùng tập đã bị chọn | Test có đại diện cho quần thể triển khai không? |
| Đánh giá sản phẩm | Chỉ ghi kết quả của người được tác động | Có nhóm đối chứng và thông tin về nhóm không được tác động không? |

### Nhãn thiếu theo cơ chế nào?

Trong thống kê dữ liệu thiếu, có thể phân biệt:

- **MCAR (Missing Completely At Random):** xác suất thiếu không phụ thuộc vào dữ liệu quan sát lẫn giá trị chưa quan sát.
- **MAR (Missing At Random):** sau khi điều kiện theo những biến **đã quan sát**, cơ chế thiếu không còn phụ thuộc vào giá trị thiếu.
- **MNAR (Missing Not At Random):** ngay cả sau khi điều kiện theo những biến quan sát, cơ chế thiếu vẫn phụ thuộc vào giá trị thiếu hoặc yếu tố không đo được có liên quan.

Ví dụ nếu người bỏ học ít phản hồi khảo sát và tình trạng bỏ học không được ghi từ nguồn khác, việc thiếu nhãn có thể là **MNAR**. Tuy nhiên, **không thể xác định chắc chắn MCAR/MAR/MNAR chỉ từ những nhãn đã quan sát**; đây là các giả định về cả phần dữ liệu không nhìn thấy.

Đừng coi **điền khuyết trung bình cho các đặc trưng** là cách khắc phục mọi thiên lệch gán nhãn. Việc mất nhãn theo kết quả có thể làm sai mục tiêu học và không được tự động sửa bởi imputer.

## 8. Hậu quả lên huấn luyện, đánh giá và khả năng khái quát hóa

Nếu mô hình học từ dữ liệu bị chọn, ta thường đang tối ưu:

\[
\min_\theta\;\mathbb E_{(X,Y)\sim P_{\mathrm{observed}}}
[\ell(f_\theta(X),Y)]
\]

trong khi ứng dụng quan tâm tới:

\[
\mathbb E_{(X,Y)\sim P_{\mathrm{target}}}
[\ell(f_\theta(X),Y)].
\]

Hai kỳ vọng **không nhất thiết giống nhau**. Điều này có thể làm:

1. **Đánh giá sai mức độ phổ biến của kết quả:** tỷ lệ hoàn thành bị ước lượng 68% thay vì 56%.
2. **Mô hình học kém trên nhóm ít được quan sát:** ít ví dụ người không còn hoạt động nên không học được các quy luật của họ.
3. **Xác suất dự đoán thiếu hiệu chỉnh:** tỉ lệ lớp trong tập train khác quần thể thật, hoặc quan hệ điều kiện thay đổi.
4. **Chỉ số kiểm thử không phản ánh triển khai:** random split một dataset thiên lệch có thể tạo train/test giống nhau **trong mẫu**, nhưng cả hai đều khác quần thể sẽ dùng.
5. **Hiệu quả can thiệp bị đánh giá sai:** chỉ nhìn nhóm nhận hỗ trợ và bỏ qua nhóm không nhận hỗ trợ sẽ không cho biết tác động nhân quả nếu có khác biệt lựa chọn.

Không phải selection bias **luôn** làm metric tăng hoặc **luôn** gây sai lệch theo một hướng. Hướng và độ lớn phụ thuộc cơ chế lựa chọn, phân phối kết quả, metric và quần thể mục tiêu. Chẳng hạn, chỉ thu thập những ca rất khó có thể làm một mô hình trông **kém hơn**, chứ không lạc quan hơn.

### Vì sao chia train/test không giải quyết được tất cả?

Một train/test split ngẫu nhiên từ **200 người trả lời khảo sát** chỉ đo khả năng khái quát hóa sang những người **tương tự người trả lời khảo sát**, nếu các giả định chia tập phù hợp. Nó không biến 200 người này thành mẫu đại diện của 1.000 người đăng ký.

Một phép chia theo thời gian hoặc theo người học rất quan trọng để tránh leakage và trùng lặp, nhưng cũng **không tự sửa cơ chế không phản hồi**. Có thể cần đồng thời:

- Tách nhóm hoặc thời điểm đúng cách.
- Xây dựng **tập đánh giá độc lập từ quần thể đích**.
- Đo tỷ lệ bao phủ và nhãn thiếu ở từng phân khúc.
- Áp dụng phương pháp hiệu chỉnh khi các giả định được đáp ứng.

## 9. Cách phát hiện thiên lệch qua kiểm toán dữ liệu

### Bước 1 — Định nghĩa population và dòng chảy chọn mẫu

Từ nguồn đăng ký, tạo bảng đếm tại từng giai đoạn: số người đủ điều kiện, có đặc trưng, có nhãn, được đưa vào train và được đưa vào test. Phân tổ theo các chiều **được phép sử dụng** và liên quan đến việc quan sát: kênh truy cập, khoảng thời gian, loại khóa, thiết bị, tình trạng hoạt động.

Mỗi dòng nên có **lý do không được chọn/không có nhãn**, chẳng hạn không tham gia khảo sát, chưa đủ 60 ngày theo dõi, lỗi đồng bộ, dữ liệu thiếu bắt buộc, người rời chương trình. Thiếu nhãn do **chưa đủ thời gian quan sát** không giống kết quả nhãn âm.

### Bước 2 — So phân phối trước và sau từng bộ lọc

| Chỉ số kiểm tra | Gợi ý cách tính | Ý nghĩa |
|---|---|---|
| Tỷ lệ được chọn | \(\#(S=1)/\#\text{eligible}\) | Mức bao phủ toàn bộ |
| Tỷ trọng nhóm | \(P(G=g)\) so với \(P(G=g\mid S=1)\) | Nhóm bị quá/thiếu đại diện |
| Tỷ lệ có nhãn | \(\#\text{có nhãn}/\#\text{eligible}\) theo nhóm | Phát hiện label availability bias |
| Thời điểm mất quan sát | Số người còn được ghi nhận theo tuần | Phát hiện rơi rụng/sống sót |
| Tỷ lệ hoàn thành theo nhóm | Ước lượng khi có nguồn nhãn tin cậy | Xem chênh lệch có liên quan kết quả không |
| Kết quả đánh giá theo nhóm | Log-loss/recall/precision... trên test phù hợp | Phát hiện lỗi dự đoán tập trung ở nhóm nào |

Phân phối khác nhau **gợi ý cần điều tra**, nhưng tự nó chưa chứng minh tác động thiên lệch lên một đại lượng cụ thể. Ngược lại, các thống kê nhìn bề ngoài giống nhau cũng không loại trừ thiên lệch theo **biến chưa đo**.

### Bước 3 — Kiểm tra thời điểm

Với nhiệm vụ dự báo:

- Ấn định thời điểm dự đoán \(t_0\).
- Đảm bảo thuộc tính nhóm và đặc trưng dùng tại \(t_0\) được biết trước hoặc đúng lúc \(t_0\).
- Định nghĩa cửa sổ nhãn \((t_0,t_0+H]\), ví dụ \(H=60\) ngày.
- Chỉ đánh giá bản ghi đã có **đủ cửa sổ theo dõi**.
- Không lọc người dự báo dựa trên việc họ còn hoạt động sau \(t_0\) trừ khi đó **chính là quần thể cần phục vụ**.

Lọc theo thông tin đến từ tương lai có thể vừa gây **selection bias** vừa tạo **look-ahead bias**.

### Bước 4 — Kiểm tra bằng một mẫu đối chứng

Nếu có thể, hãy thu thập một **mẫu kiểm toán độc lập** từ sổ đăng ký đầy đủ, theo dõi cả người ít hoạt động và ghi nhận nhãn bằng cùng quy tắc. Mẫu kiểm toán giúp:

- Ước lượng tỷ trọng thực của từng nhóm.
- Ước lượng khoảng cách giữa kết quả trên mẫu quan sát và quần thể đích.
- Kiểm tra các giả định về cơ chế mất nhãn.

Thu thập đối chứng phải tuân thủ chính sách dữ liệu và quyền riêng tư; không nên truy cập dữ liệu cá nhân mới chỉ vì muốn tăng số mẫu.

## 10. Sửa thiên lệch khi có đủ thông tin: phân tầng và gán trọng số

### A. Điều chỉnh theo tỷ trọng nhóm

Giả sử biết chắc quần thể mục tiêu gồm **60%** người hoạt động tuần đầu và **40%** ít hoạt động, đồng thời tin rằng trong **mỗi nhóm**, mẫu khảo sát đại diện cho kết quả hoàn thành của nhóm ấy.

Khi đó ước lượng theo phân tầng:

\[
\hat p_{\mathrm{adjusted}}
=P_{\mathrm{target}}(G=\mathrm{active})
\hat p(Y=1\mid G=\mathrm{active},S=1)
+P_{\mathrm{target}}(G=\mathrm{low})
\hat p(Y=1\mid G=\mathrm{low},S=1).
\]

Thay số:

\[
\hat p_{\mathrm{adjusted}}
=0{,}60\times(128/160)
+0{,}40\times(8/40)
=0{,}56.
\]

Đây là **hậu phân tầng (post-stratification)** đơn giản. Nó cho 56% trong ví dụ vì dữ liệu được xây dựng để **tỷ lệ trong từng nhóm của khảo sát đúng bằng tỷ lệ trong quần thể**. Trên dữ liệu thật, con số có sai số thống kê và có thể còn thiên lệch trong nhóm.

### B. Trọng số nghịch xác suất được chọn

Nếu biết hoặc có thể ước lượng xác suất một đơn vị được quan sát:

\[
\pi_i=P(S_i=1\mid X_i),
\qquad w_i=\frac{1}{\pi_i},
\]

một ước lượng trung bình có chuẩn hóa là:

\[
\boxed{\hat\mu_{\mathrm{IPW}}=
\frac{\sum_{i:S_i=1}w_iY_i}
{\sum_{i:S_i=1}w_i}.}
\]

Trong ví dụ, nếu mẫu được chọn với xác suất đồng đều **bên trong từng nhóm**:

| Nhóm | Số trong quần thể | Số trong mẫu | \(\pi_g\) | \(w_g=1/\pi_g\) |
|---|---:|---:|---:|---:|
| Hoạt động tuần đầu | 600 | 160 | \(160/600=0{,}2667\) | 3,75 |
| Ít hoạt động tuần đầu | 400 | 40 | \(40/400=0{,}10\) | 10 |

Khi đó:

\[
\hat p_{\mathrm{IPW}}
=\frac{128\times3{,}75+8\times10}
{160\times3{,}75+40\times10}
=\frac{560}{1000}=0{,}56.
\]

**Giả định rất quan trọng:**

1. **Quần thể và mẫu được định nghĩa đúng**, cùng đơn vị quan sát và cùng biến kết quả.
2. **Positivity/overlap:** mọi nhóm cần suy luận có cơ hội được chọn khác 0; nếu một nhóm **không bao giờ** được lấy mẫu, không thể ước lượng kết quả nhóm ấy chỉ bằng trọng số.
3. **Tính đại diện có điều kiện / khả năng bỏ qua cơ chế chọn:** sau khi điều kiện theo các biến \(X\) dùng trong mô hình xác suất chọn mẫu, việc được chọn không còn liên quan đến kết quả chưa quan sát theo cách gây sai lệch cần hiệu chỉnh.
4. **Xác suất chọn và kết quả quan sát đáng tin:** xác suất chọn ước lượng sai hoặc nhãn sai sẽ ảnh hưởng hiệu chỉnh.

Khi xác suất chọn rất nhỏ, trọng số có thể rất lớn, làm tăng **phương sai** và nhạy với vài bản ghi. Có thể cân nhắc chuẩn hóa, chặn trọng số (*clipping*) hoặc thiết kế mẫu bổ sung, nhưng những biện pháp này tạo sự đánh đổi giữa bias và variance. Không nên tuyên bố rằng chỉ cần nhân trọng số là dữ liệu “hết thiên lệch”.

### C. Thay đổi cách thu thập để sửa nguyên nhân gốc

- Lấy mẫu xác suất từ **khung đầy đủ** thay vì chỉ những bản ghi dễ truy cập.
- Phân tầng theo những nhóm quan trọng và định trước quota/khả năng lấy mẫu.
- Tăng phản hồi của nhóm ít tham gia bằng cách phù hợp, tránh gây áp lực hoặc thu thập ngoài quyền cho phép.
- Thu thập nhãn từ nguồn **độc lập với hành vi tiếp tục hoạt động**, khi mục tiêu và quyền dữ liệu cho phép.
- Giữ thông tin về những người không phản hồi, ít nhất ở dạng đếm/tổng hợp để đo bao phủ.
- Dùng **tập test độc lập** hoặc kiểm toán có tính đại diện, thay vì chỉ đánh giá trên tập đã được cân bằng nhân tạo.

## 11. Khi nào không thể sửa chỉ bằng trọng số?

Trọng số có ích khi ta biết đủ về cơ chế lựa chọn, nhưng có những trường hợp **không thể nhận diện kết quả đích** từ dữ liệu hiện có.

### Một nhóm hoàn toàn vắng mặt

Giả sử mẫu chỉ chứa **600 người hoạt động**, không có nhãn của **400 người ít hoạt động**. Nếu mục tiêu là toàn bộ 1.000 người, tỷ lệ hoàn thành của nhóm 400 người có thể là 0%, 20%, 80% hoặc giá trị khác; dữ liệu trên 600 người **không cho biết giá trị đó**.

Khi chỉ biết nhóm hoạt động có 480 người hoàn thành, tỷ lệ toàn quần thể có thể nằm trong khoảng:

\[
\frac{480+0}{1000}\le p_{\mathrm{target}}
\le\frac{480+400}{1000},
\]

tức là từ **48% đến 88%**, nếu không có thông tin bổ sung về kết quả của nhóm còn lại. Con số thật 56% trong ví dụ chỉ biết được nhờ **bảng kiểm kê đầy đủ** đã giả định ở đầu bài.

### Lựa chọn phụ thuộc trực tiếp vào nhãn chưa quan sát

Nếu những người bỏ học không phản hồi vì chính trải nghiệm làm họ bỏ học, các biến đã lưu có thể không đủ để giải thích việc mất nhãn. Khi đó giả định MAR/selection ignorability khó bảo đảm. Cần **nghiên cứu độ nhạy**, thu thập bổ sung hoặc sử dụng một thiết kế nghiên cứu khác, thay vì ngầm giả định nhãn của người không phản hồi giống nhóm có phản hồi.

### Đại lượng đích không tồn tại cho người bị loại

“Điểm bài thi cuối khóa của mọi người đăng ký” có thể không xác định cho người **chưa từng làm bài thi cuối**. Nếu quy ước gán 0 điểm cho họ, đó là một **định nghĩa outcome mới** cần thảo luận, không phải bước làm sạch trung lập.

Một lựa chọn khác có thể là “tỷ lệ tham gia và vượt qua bài thi cuối” — outcome này được định nghĩa rõ cho mọi người đăng ký, miễn là quy trình theo dõi đủ đầy. Hãy sửa câu hỏi nghiên cứu trước khi sửa thuật toán.

## 12. Mã Python tái hiện ví dụ và cách tính trọng số

Ví dụ dùng **pandas** với **số tổng hợp giả định**, không phải hồ sơ thật. Bảng cố tình biểu diễn một mẫu khảo sát có tỷ lệ hoàn thành **trong từng nhóm** bằng tỷ lệ toàn quần thể, để chỉ làm rõ sai lệch do **cơ cấu mẫu**.

~~~python
import pandas as pd

summary = pd.DataFrame({
    "group": ["active_week1", "low_activity_week1"],
    "population_n": [600, 400],
    "population_completed": [480, 80],
    "survey_n": [160, 40],
    "survey_completed": [128, 8],
})

# 1. Tỷ lệ của quần thể đầy đủ và tỷ lệ mẫu khảo sát.
population_rate = (
    summary["population_completed"].sum()
    / summary["population_n"].sum()
)
survey_rate = (
    summary["survey_completed"].sum()
    / summary["survey_n"].sum()
)

# 2. Tỷ lệ hoàn thành được quan sát trong từng nhóm.
summary["survey_rate_by_group"] = (
    summary["survey_completed"] / summary["survey_n"]
)
summary["population_share"] = (
    summary["population_n"] / summary["population_n"].sum()
)

# 3. Hậu phân tầng theo tỷ trọng quần thể mục tiêu.
post_stratified_rate = (
    summary["population_share"] * summary["survey_rate_by_group"]
).sum()

# 4. IPW với xác suất chọn mẫu biết trước trong ví dụ.
summary["selection_probability"] = (
    summary["survey_n"] / summary["population_n"]
)
summary["ipw"] = 1.0 / summary["selection_probability"]
weighted_rate = (
    (summary["survey_completed"] * summary["ipw"]).sum()
    / (summary["survey_n"] * summary["ipw"]).sum()
)

print(f"Toan quan the: {population_rate:.0%}")
print(f"Mau khao sat: {survey_rate:.0%}")
print(f"Hau phan tang: {post_stratified_rate:.0%}")
print(f"IPW: {weighted_rate:.0%}")
print(summary[[
    "group", "population_share", "selection_probability", "ipw"
]])
~~~

Kết quả của bốn tỷ lệ:

~~~text
Toan quan the: 56%
Mau khao sat: 68%
Hau phan tang: 56%
IPW: 56%
~~~

**Điều chương trình chứng minh:** trong ví dụ số đã định nghĩa, phép tính hậu phân tầng và IPW khôi phục tỷ lệ tổng thể khi tỷ lệ từng nhóm được quan sát đúng và xác suất chọn theo nhóm đã biết.

**Điều chương trình không chứng minh:** rằng cách lấy mẫu khảo sát thật là ngẫu nhiên trong từng nhóm, rằng ta biết cơ chế mất nhãn, hoặc rằng weighting luôn sửa được selection bias. Trong thực tế, đôi khi chỉ **biết** tỷ trọng nhóm của quần thể mà không có nhãn thật của toàn quần thể; khi đó không thể tính **population_rate** để kiểm chứng trực tiếp như ví dụ.

## 13. Một quy trình kiểm soát thiên lệch trước khi huấn luyện

### Trước khi thu thập dữ liệu

1. Xác định **mục tiêu ra quyết định**: dự báo cho tất cả người đăng ký, người còn hoạt động hay người đủ điều kiện nhận hỗ trợ?
2. Định nghĩa đơn vị quan sát và mốc \(t_0\); tách dữ liệu sẵn có ở \(t_0\) khỏi nhãn theo dõi sau \(t_0\).
3. Tạo hoặc nhận diện **khung mẫu đầy đủ**; ghi bộ lọc và nguồn dữ liệu.
4. Lập kế hoạch đo **tỷ lệ mất quan sát/mất nhãn** và các nhóm có nguy cơ bị bỏ sót.

### Khi chuẩn bị dữ liệu và gán nhãn

1. Lưu số lượng đơn vị **trước và sau** từng bước lọc, không chỉ lưu tập cuối.
2. Gắn **mã lý do thiếu nhãn** khi được phép; phân biệt chưa đến thời điểm có nhãn, không phản hồi, lỗi đồng bộ và không đủ điều kiện.
3. Kiểm tra việc gán nhãn có phụ thuộc vào kết quả tương lai hoặc một quyết định can thiệp hay không.
4. Nếu dùng lấy mẫu tăng lớp hiếm, lưu **quy tắc lấy mẫu/tỷ lệ lấy mẫu**, không dùng tập cân bằng nhân tạo làm phép đo tỷ lệ thật của quần thể.

### Khi huấn luyện và đánh giá

1. Chia train/validation/test theo **đơn vị và thời gian thích hợp** để tránh trùng lặp và rò rỉ.
2. Chọn tập test phản ánh **quần thể sẽ triển khai**. Với dữ liệu rơi rụng, cân nhắc mẫu đánh giá độc lập và phương pháp hiệu chỉnh có giả định rõ.
3. Báo cáo metric tổng thể **và theo nhóm**, kèm số lượng mẫu, độ phủ nhãn và bất định.
4. So sánh mô hình với baseline trên **cùng tập kiểm thử**, không chỉ chọn thuật toán có kết quả train cao.
5. Kiểm tra khả năng khái quát hóa theo cohort thời gian, kênh truy cập và nhóm hành vi.

### Sau khi triển khai

1. Theo dõi nhóm nào **không còn được quan sát** và dữ liệu đầu vào có đổi phân phối không.
2. Đo chênh lệch giữa nhóm **được gắn nhãn** và nhóm **không được gắn nhãn**.
3. Khi có nhãn đến sau, đánh giá theo thời gian và kiểm tra thay đổi do chính **hành động của hệ thống** gây ra.
4. Giữ phiên bản định nghĩa cohort, quy trình lọc, chính sách gán nhãn, mô hình và tiêu chí đánh giá để có thể tái hiện kết luận.

## 14. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Dữ liệu có 1 triệu dòng thì chắc đại diện.” | Kích thước lớn không khắc phục một cơ chế lấy mẫu sai hệ thống. |
| “Lấy train/test ngẫu nhiên là hết selection bias.” | Nếu cả hai lấy từ cùng một quần thể bị chọn, test vẫn có thể không phản ánh nơi triển khai. |
| “Sampling bias, selection bias và survivorship bias luôn là ba loại riêng biệt.” | Sampling và survivorship thường là **cơ chế cụ thể** của selection bias. |
| “Người không trả lời khảo sát tương đương trả lời không.” | Không phản hồi là **thiếu quan sát**, không phải một nhãn kết quả. |
| “Chỉ cần cân bằng số lớp 50/50 là hết thiên lệch.” | Cân bằng lớp không tự khôi phục quan hệ trong quần thể hoặc sửa mất nhãn có hệ thống. |
| “Tỷ lệ 80% trên người hoạt động là sai.” | Nó đúng cho nhóm người hoạt động, nhưng không thể tự suy ra tỷ lệ của tất cả người đăng ký. |
| “Survivorship chỉ xảy ra với công ty còn tồn tại.” | Trong học máy, mọi bộ lọc theo **tiếp tục tham gia/còn được ghi nhận** đều có thể tạo survivorship bias. |
| “IPW lúc nào cũng sửa được kết quả.” | IPW đòi hỏi xác suất chọn đủ đúng, overlap và giả định thiếu/chọn được giải thích bởi biến quan sát. |
| “Nhóm không có nhãn nghĩa là nhóm không có biến cố.” | Không có dữ liệu nhãn không có nghĩa nhãn bằng 0. |
| “Metric test cao chứng minh mô hình áp dụng cho mọi nhóm.” | Cần xem test bao phủ ai, số lượng từng nhóm và phân phối khi triển khai. |
| “Selection bias luôn làm chỉ số cao hơn thực tế.” | Chiều sai lệch phụ thuộc cơ chế chọn và đại lượng đo. |
| “Phát hiện phân phối giữa các nhóm giống nhau nghĩa là không có bias.” | Vẫn có thể có thiên lệch do các biến chưa đo hoặc cơ chế nhãn. |

## 15. Bài tập vận dụng

Hãy làm trước khi xem phần tự đối chiếu.

### Bài 1 — Xác định quần thể

Một nhóm báo cáo “85% người học hài lòng” dựa trên khảo sát chỉ gửi cho người **vừa hoàn thành** chương trình. Phát biểu ấy có thể đúng cho quần thể nào? Vì sao không nên tự động gán cho **mọi người đã đăng ký**? Bạn cần thu thập thêm điều gì?

### Bài 2 — Tính tỷ lệ theo trọng số

Trong một quần thể mới, 70% người học thuộc nhóm A và 30% nhóm B. Khảo sát lại có 40% người từ A và 60% từ B. Tỷ lệ thành công quan sát trong từng nhóm lần lượt là 90% (A) và 30% (B).

1. Tính tỷ lệ thành công **chưa hiệu chỉnh** trên mẫu.
2. Tính tỷ lệ **hậu phân tầng** theo cơ cấu quần thể.
3. Nêu ít nhất một giả định để tỷ lệ hậu phân tầng có ý nghĩa.

### Bài 3 — Phân biệt cơ chế

Chọn tên gọi phù hợp nhất, có thể chọn nhiều hơn một:

1. Một bộ dữ liệu chỉ gồm người dùng còn đăng nhập sau sáu tháng.
2. Khảo sát tuyển người dùng chủ yếu từ kênh quảng cáo trả phí trong khi phần lớn người dùng đến từ kênh khác.
3. Nhãn cuối khóa chỉ xuất hiện cho người làm bài thi cuối.
4. Tập train được cố ý oversample lớp hiếm rồi đánh giá trên tập test giữ đúng phân phối quần thể.

### Bài 4 — Có sửa được bằng trọng số không?

Trong 1.000 người đăng ký, bạn chỉ quan sát được **600 người hoạt động tuần đầu**, với **480 người hoàn thành**. Không có nhãn của 400 người còn lại. Nếu không thêm giả định về nhóm vắng mặt, tỷ lệ hoàn thành của toàn quần thể có thể nằm trong khoảng nào? Có thể nhân trọng số cho 600 người để suy ra chính xác tỷ lệ không?

### Bài 5 — Thiết kế kiểm tra cho bộ phân loại

Bạn đang xây mô hình dự báo ai có khả năng ngừng học trong 14 ngày. Dữ liệu có nhãn chỉ từ những người đăng nhập trở lại sau ngày dự báo. Hãy thiết kế tối thiểu:

- Định nghĩa quần thể mục tiêu và mốc dự báo.
- Một phép kiểm tra điều kiện có nhãn và một cách thu thập kiểm toán phù hợp.
- Một cách chia train/test tránh rò rỉ.
- Hai chỉ số báo cáo ngoài accuracy.
- Cách ghi nhận giới hạn suy luận nếu nhóm không quay lại **không có nhãn**.

### Gợi ý tự đối chiếu

1. Tỷ lệ 85% có thể chỉ mô tả **người hoàn thành và trả lời**. Nhóm bỏ dở, không làm khảo sát có thể có đánh giá khác. Cần xác định đại lượng hài lòng cho người bỏ dở, khung đăng ký đầy đủ và cơ chế thu thập ý kiến không phụ thuộc quá mức vào hoàn thành.
2. Tỷ lệ khảo sát: \(0{,}4\times0{,}9+0{,}6\times0{,}3=0{,}54\) hay **54%**. Hậu phân tầng: \(0{,}7\times0{,}9+0{,}3\times0{,}3=0{,}72\) hay **72%**. Cần giả định mẫu trong từng nhóm phản ánh kết quả của toàn bộ nhóm đó, và cơ cấu quần thể đúng.
3. (1) **Survivorship bias**, đồng thời thuộc nhóm selection bias. (2) **Sampling/coverage bias** nếu mục tiêu là tất cả người dùng. (3) **Selection/label availability bias**, có thể liên quan survivorship nếu thi cuối là điều kiện sống sót. (4) **Không mặc nhiên là sai lầm** nếu chủ đích và test đúng quần thể; cần chú ý hiệu chỉnh xác suất và chính sách ngưỡng.
4. Số hoàn thành chưa biết ở nhóm 400 có thể từ 0 đến 400, nên tỷ lệ chung từ \((480+0)/1000=48\%\) đến \((480+400)/1000=88\%\). **Không thể xác định chính xác bằng trọng số** khi cả một nhóm không có dữ liệu kết quả và không có giả định/bằng chứng bổ sung.
5. Chọn cohort ở \(t_0\), đặc trưng chỉ trước \(t_0\), nhãn xác minh trên \((t_0,t_0+14]\) qua nguồn theo dõi bao phủ cả người không quay lại nếu được phép; so tỷ lệ có nhãn theo nhóm, dùng mẫu kiểm toán/đối chứng, chia theo người và thời gian, đo log-loss hoặc PR-AUC/recall cùng tỷ lệ thiếu nhãn; nếu nhóm không quay lại vẫn thiếu nhãn, báo **không đủ bằng chứng khái quát hóa** cho nhóm đó.

## 16. Checklist trước khi tin vào dữ liệu và metric

| Câu hỏi | Dấu hiệu đã có câu trả lời |
|---|---|
| **Đang suy luận cho ai?** | Có định nghĩa quần thể, đơn vị và giai đoạn mục tiêu |
| **Mẫu đến từ đâu?** | Có khung lấy mẫu, bộ lọc và lý do được chọn |
| **Ai bị bỏ sót?** | Có bảng số lượng và tỷ lệ mất quan sát theo giai đoạn/nhóm |
| **Nhãn có cho mọi nhóm không?** | Có tỷ lệ nhãn thiếu và nguyên nhân theo nhóm |
| **Có lọc theo kết quả tương lai không?** | Mốc \(t_0\) và các cửa sổ dữ liệu được ghi rõ |
| **Test đại diện cho đâu?** | Có mô tả phân phối test và quần thể triển khai |
| **Có thiên lệch do người sống sót không?** | Có báo cáo cả nhóm rời cuộc hoặc chỉ rõ hạn chế |
| **Có thể hiệu chỉnh không?** | Có tỷ trọng đích, overlap, cơ chế chọn và giả định rõ |
| **Mức bất định thế nào?** | Có số mẫu, ước lượng độ biến thiên/khoảng tin cậy phù hợp |
| **Có thể tái hiện phân tích không?** | Có phiên bản cohort, logic lọc, nhãn, mã và metric |

**Ghi nhớ:** **Selection bias** hỏi *vì sao một bản ghi được quan sát*; **sampling bias** hỏi *cơ cấu mẫu khác cơ cấu đích thế nào do cách lấy mẫu*; **survivorship bias** hỏi *những người rời khỏi quá trình đã biến mất ra sao*. Muốn huấn luyện và đánh giá mô hình có khả năng khái quát hóa, phải đối chiếu **quần thể mục tiêu, cơ chế có dữ liệu/nhãn, cách chia kiểm thử và giả định hiệu chỉnh**. Đừng để một con số đẹp trên tập dữ liệu sẵn có thay thế cho câu hỏi ban đầu của bài toán.
