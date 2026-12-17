# Ảnh hưởng của cỡ mẫu và sự phụ thuộc giữa các quan sát

Một nhóm sản phẩm phân tích **1.000 sự kiện** và báo cáo “tỷ lệ chuyển đổi là 50%, khoảng sai số chỉ khoảng ±3 điểm phần trăm”. Nghe có vẻ khá chắc chắn. Nhưng nếu 1.000 sự kiện ấy thực ra đến từ **100 người dùng**, mỗi người có 10 sự kiện và hành vi trong cùng một người có xu hướng giống nhau, thì có thực sự sở hữu **1.000 thông tin độc lập** hay không?

Đây là trọng tâm của bài học **“Ảnh hưởng của cỡ mẫu và sự phụ thuộc giữa các quan sát”** trong chương **Xác suất và lấy mẫu**. Cỡ mẫu lớn giúp giảm biến động ngẫu nhiên khi dữ liệu bổ sung mang thông tin mới. Tuy nhiên, các sự kiện lặp của một người, đơn hàng cùng nhà cung cấp, người dùng trong cùng khu vực, hay số liệu hàng ngày có tính tự tương quan đều có thể **phụ thuộc nhau**. Khi bỏ qua cấu trúc đó, nhà phân tích dễ **đánh giá sai độ chính xác, khoảng tin cậy, p-value, sức mạnh kiểm định và kích thước mẫu cần thu thập**.

Trong module **DATA_ANALYTICS**, kiến thức này được sử dụng khi biến câu hỏi kinh doanh thành kế hoạch lấy mẫu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm A/B, phân khúc hoặc dự báo. Mục tiêu không phải chỉ tính ra một số đẹp, mà là **ước lượng mức độ chắc chắn phù hợp với cách dữ liệu thực sự được tạo ra** rồi đưa ra khuyến nghị có căn cứ.

Sau bài học, người học có thể:

- Phân biệt **số dòng**, **số người dùng**, **đơn vị được lấy mẫu**, **đơn vị ngẫu nhiên hóa** và **đơn vị suy luận**.
- Giải thích vì sao sai số chuẩn thường giảm theo \(1/\sqrt n\) trong mô hình quan sát độc lập, và vì sao tăng gấp bốn số quan sát mới xấp xỉ giảm một nửa sai số.
- Nhận diện sự phụ thuộc trong dữ liệu lặp theo người dùng, tài sản, nhà cung cấp, lớp/chi nhánh, khu vực, thời gian hoặc mạng lưới.
- Tính **hệ số tương quan nội cụm (ICC)**, **design effect** và **cỡ mẫu hiệu dụng** ở mức minh họa, đồng thời hiểu giới hạn của các công thức xấp xỉ.
- Tránh **pseudoreplication** (coi những dòng lặp là nhiều đơn vị độc lập).
- Chọn cách tính bất định phù hợp: tổng hợp theo người dùng, sai số chuẩn có điều chỉnh cụm, bootstrap theo cụm hoặc mô hình có cấu trúc lặp.
- Đưa sự phụ thuộc vào kế hoạch thu thập dữ liệu và thử nghiệm A/B thay vì chỉ sửa con số sau khi chạy.
- Báo cáo số người dùng/cụm, số sự kiện, mẫu số, giả định và giới hạn trước khi diễn giải ý nghĩa thống kê.

## 1. Đếm đúng đơn vị: 1.000 dòng có thể chỉ có 100 người dùng

Một bảng phân tích thường có nhiều loại “đơn vị” khác nhau.

| Khái niệm | Định nghĩa | Ví dụ nền tảng cho thuê |
| --- | --- | --- |
| **Đơn vị quan sát** (*observational unit*) | Một dòng hoặc đơn vị mà biến được ghi nhận | Một lượt xem tài sản, một yêu cầu thuê |
| **Đơn vị lấy mẫu** (*sampling unit*) | Đơn vị được chọn vào tập phân tích | Một người dùng được chọn khảo sát |
| **Đơn vị ngẫu nhiên hóa** (*randomization unit*) | Đơn vị nhận phân bổ xử lý/đối chứng | Một tài khoản người dùng trong A/B |
| **Cụm** (*cluster*) | Các dòng có chung nguồn phụ thuộc | Nhiều sự kiện của cùng người dùng hoặc cùng tài sản |
| **Đơn vị suy luận** | Đối tượng mà kết luận muốn áp dụng | Người dùng đủ điều kiện trong tháng, không phải mọi event trên toàn cầu |
| **Số dòng \(N\)** | Số bản ghi sau lọc | 1.000 sự kiện |
| **Số cụm \(G\)** | Số nhóm độc lập ở cấp được giả định | 100 người dùng |

Ví dụ, mỗi người trong 100 người dùng tạo ra đúng 10 sự kiện: ta có **N = 1.000 dòng**, nhưng chỉ **G = 100 người dùng**. Nếu mỗi lần nhấp trong một người dùng phản ánh cùng mức độ quan tâm, các dòng của người ấy không độc lập.

Đặt câu hỏi rõ ràng:

1. Ta muốn tỷ lệ **sự kiện** có chuyển đổi, tỷ lệ **yêu cầu** được xác nhận hay tỷ lệ **người dùng** có ít nhất một chuyển đổi?
2. Nếu một người phát sinh 100 sự kiện, họ nên đóng góp **100 lần** hay **một đơn vị** cho KPI?
3. Dữ liệu có cấu trúc lồng nhau: sự kiện trong phiên, phiên trong người dùng, người dùng trong nhà cung cấp/khu vực?
4. Ai là đơn vị được chọn hoặc ngẫu nhiên hóa trong quá trình thu thập dữ liệu?
5. Các đơn vị nào thực sự có thể coi là độc lập một cách hợp lý?

Một bảng có nhiều dòng **không tự xác định** số lượng thông tin độc lập. Cỡ mẫu đúng và công thức bất định phải đi theo **đại lượng đích và thiết kế thu thập**.

## 2. Khi các quan sát độc lập: cỡ mẫu lớn giúp giảm sai số thế nào?

### 2.1. Trung bình mẫu

Giả sử \(X_1,\dots,X_n\) là các quan sát **độc lập, cùng phân phối**, có phương sai hữu hạn \(\sigma^2\). Trung bình:

\[
\bar X=\frac{1}{n}\sum_{i=1}^n X_i.
\]

Khi ấy:

\[
\operatorname{Var}(\bar X)=\frac{\sigma^2}{n},
\qquad
SE(\bar X)=\frac{\sigma}{\sqrt n}.
\]

Trong thực tế chưa biết \(\sigma\), nhà phân tích thường thay bằng độ lệch chuẩn mẫu \(s\):

\[
\widehat{SE}(\bar X)=\frac{s}{\sqrt n}.
\]

**Sai số chuẩn (standard error, SE)** đo mức biến động của *ước lượng* giữa những lần lấy mẫu giả định theo cùng quy trình. Nó không phải **độ lệch chuẩn của các giá trị cá nhân**, và cũng không đo mọi loại lỗi hệ thống.

Nếu phương sai và thiết kế giữ nguyên:

- Tăng n **4 lần** → SE xấp xỉ **giảm một nửa**.
- Tăng n **9 lần** → SE xấp xỉ **còn một phần ba**.
- Tăng n **2 lần** → SE nhân khoảng \(1/\sqrt2\approx0,707\), chứ không giảm một nửa.

### 2.2. Tỷ lệ nhị phân

Với kết quả \(Y_i\in\{0,1\}\) độc lập và có cùng xác suất thành công \(p\):

\[
\hat p=\frac{\sum_iY_i}{n},
\qquad
SE(\hat p)\approx\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Đây là **xấp xỉ dựa trên mẫu Bernoulli độc lập**. Khoảng dạng chuẩn 95% thường được viết:

\[
\hat p\ \pm\ 1,96\times SE(\hat p),
\]

nhưng không nên áp dụng máy móc khi n nhỏ, số thành công/thất bại rất ít, tỷ lệ sát 0 hoặc 1, có trọng số hay các quan sát phụ thuộc. Khi có thể sử dụng mô hình nhị thức độc lập phù hợp, khoảng **Wilson** hoặc phương pháp khác phù hợp có thể tốt hơn xấp xỉ chuẩn đơn giản.

### 2.3. Ví dụ n tăng bốn lần

Giả định trong từng tình huống tỷ lệ quan sát là **50%**, các đơn vị được lấy mẫu độc lập và đủ điều kiện để dùng xấp xỉ chuẩn.

| n độc lập | SE xấp xỉ | Biên sai số 95% xấp xỉ |
| ---: | ---: | ---: |
| 100 | 5,00 điểm % | ±9,80 điểm % |
| 400 | 2,50 điểm % | ±4,90 điểm % |
| 1.600 | 1,25 điểm % | ±2,45 điểm % |
| 6.400 | 0,625 điểm % | ±1,225 điểm % |

Đây là **biên sai số lấy mẫu của mô hình minh họa**, không phải chứng nhận tổng sai số thực tế. Nếu 1.600 dòng chỉ đến từ một nhóm người dùng hoặc bỏ sót khách không dùng ứng dụng thường xuyên, việc tăng số dòng chưa chắc làm kết luận đại diện hơn.

## 3. Cỡ mẫu lớn không sửa được thiên lệch chọn mẫu

Giả sử nền tảng có hai nhóm: người dùng thường xuyên và người dùng hiếm khi truy cập. Một khảo sát chỉ hiện trên trang chủ của ứng dụng có thể thu **100.000 câu trả lời**, nhưng người hiếm khi mở ứng dụng có xác suất được khảo sát thấp hơn nhiều hoặc bằng 0.

Kết quả có thể rất ổn định **đối với nhóm được khảo sát**, nhưng sai khi suy rộng thành toàn bộ người dùng.

Cần phân biệt:

| Vấn đề | Cỡ mẫu lớn có tự sửa được không? | Hành động phù hợp |
| --- | --- | --- |
| **Biến động lấy mẫu ngẫu nhiên** | Thường giảm khi tăng số đơn vị độc lập | Tăng mẫu đúng thiết kế |
| **Coverage bias**: một nhóm không thể vào mẫu | **Không** | Điều chỉnh khung lấy mẫu, bao phủ nguồn |
| **Nonresponse bias**: khả năng trả lời khác theo kết quả | **Không bảo đảm** | Đo tỷ lệ phản hồi, khảo sát bổ sung, weighting có giả định |
| **Tracking lỗi tập trung ở một thiết bị** | **Không** | Đối chiếu nguồn server/client, sửa tracking |
| **Nhiều bản ghi trùng** | Có thể làm tình hình tệ hơn | Khử trùng đúng khóa và xác nhận grain |
| **Quan sát phụ thuộc** | Số dòng lớn có thể tạo độ tin cậy giả | Mô hình hóa cấu trúc phụ thuộc và số cụm |

**Độc lập và đại diện là hai trục khác nhau.** Một mẫu có thể gồm nhiều người độc lập nhưng không đại diện; hoặc có thể bao phủ gần toàn bộ giao dịch nhưng chứa nhiều dòng tương quan trong mỗi người dùng.

Nếu một phân tích bao gồm **toàn bộ quần thể hữu hạn tại một thời điểm**, có thể không có sai số lấy mẫu ngẫu nhiên cho chính tổng thể ấy. Nhưng vẫn còn lỗi đo lường, dữ liệu thiếu, biến thiên quá trình qua thời gian và độ bất định khi dự đoán kỳ tương lai. Không dùng một công thức SE mặc định mà không nêu **nguồn bất định muốn mô tả**.

## 4. Sự phụ thuộc xuất hiện ở đâu trong dữ liệu kinh doanh?

Hai quan sát phụ thuộc khi biết thông tin của quan sát thứ nhất làm thay đổi phân phối xác suất của quan sát thứ hai, theo mô hình đang xét. **Không độc lập** không đồng nghĩa chúng có cùng giá trị; đó là thuộc tính của cơ chế tạo dữ liệu.

Các cấu trúc quen thuộc:

| Cấu trúc | Ví dụ | Vì sao dữ liệu có thể phụ thuộc? |
| --- | --- | --- |
| **Sự kiện lặp trong người dùng** | 10 lượt xem của một người | Cùng nhu cầu, thiết bị, lịch sử |
| **Yêu cầu lặp trong người dùng** | Một khách tạo nhiều yêu cầu thuê | Cùng năng lực tài chính và hành vi |
| **Yêu cầu trong tài sản** | Nhiều khách gửi tới cùng một căn hộ | Cùng giá, địa điểm, chất lượng tin đăng |
| **Người dùng trong nhà cung cấp/chi nhánh** | Khách do cùng đội vận hành xử lý | Cùng quy trình hoặc chất lượng dịch vụ |
| **Theo thời gian** | Tỷ lệ chuyển đổi hằng ngày | Mùa vụ, chiến dịch, tự tương quan |
| **Theo khu vực** | Giá thuê trong cùng khu phố | Điều kiện kinh tế, hạ tầng, nguồn cung |
| **Theo mạng lưới** | Người dùng giới thiệu bạn bè | Ảnh hưởng qua kết nối và lan truyền |
| **Đo cặp trước/sau** | Điểm hài lòng cùng người trước và sau tính năng | Hai phép đo chia sẻ đặc tính cá nhân |

Không thể giải quyết mọi cấu trúc bằng cách “lấy thêm dòng”. Ví dụ, nếu sự kiện trong cùng người tương quan do nhu cầu, tăng số event mỗi người có thể ít hữu ích hơn việc **đo thêm người dùng độc lập**.

### 4.1. Phụ thuộc không luôn làm phương sai tăng

Trong nhiều ví dụ cùng cụm, các dòng có **tương quan dương**; dùng SE giả định độc lập khi đó thường **đánh giá thấp** bất định.

Nhưng có những thiết kế **cặp ghép** hoặc **blocking** tạo lợi ích: khi hai phép đo cùng người có tương quan dương, biến thiên của **hiệu số trước–sau** có thể nhỏ hơn so với xử lý hai mẫu như độc lập. Vì:

\[
\operatorname{Var}(Y_{\mathrm{sau}}-Y_{\mathrm{trước}})
=
\operatorname{Var}(Y_{\mathrm{sau}})
+\operatorname{Var}(Y_{\mathrm{trước}})
-2\operatorname{Cov}(Y_{\mathrm{sau}},Y_{\mathrm{trước}}).
\]

Vậy không thể phát biểu rằng “mọi phụ thuộc đều làm SE lớn hơn”. Hướng tác động phụ thuộc **đại lượng đang ước lượng** và **cấu trúc covariance**.

## 5. Pseudoreplication: 120 sự kiện không phải 120 người độc lập

Xét **12 người dùng**, mỗi người tạo **10 sự kiện**. Giả sử, để minh họa cực đoan, **6 người có tất cả 10 sự kiện được gắn kết quả 1**, còn **6 người có tất cả 10 sự kiện gắn 0**. Có:

- **120 dòng sự kiện**.
- **12 cụm người dùng**.
- **60 sự kiện thành công / 120 sự kiện = 50%**.
- Trong từng người dùng, kết quả của 10 sự kiện **giống hệt nhau**.

Nếu coi 120 dòng độc lập như các phép thử Bernoulli:

\[
SE_{\mathrm{naive}}\approx\sqrt{0{,}5\times0{,}5/120}
\approx0{,}0456,
\]

tức **4,56 điểm phần trăm**.

Nhưng ở ví dụ này, 10 dòng của cùng một người **không mang 10 thông tin độc lập về sự khác biệt giữa người dùng**. Nếu xem người dùng là các cụm độc lập, mỗi người đóng góp một tỷ lệ 0 hoặc 1. Xấp xỉ nhị thức với **12 đơn vị độc lập** cho:

\[
SE_{\mathrm{cluster,\ approx}}
\approx\sqrt{0{,}5\times0{,}5/12}
\approx0{,}1443,
\]

tức **14,43 điểm phần trăm**, lớn hơn nhiều so với 4,56 điểm phần trăm.

Hai phép tính này được trình bày để so sánh **mô hình giả định**, không phải là hai công thức suy luận có hiệu lực tự động trên mọi bộ dữ liệu 12 người. Với 12 cụm, suy luận thực tế còn cần phương pháp phù hợp số cụm nhỏ, chẳng hạn ước lượng theo người dùng cùng khoảng tin cậy thích hợp. Sai số chuẩn từ phương sai mẫu của 12 tỷ lệ người dùng cũng có điều chỉnh bậc tự do, nên không nhất thiết đúng bằng 14,43 điểm phần trăm.

**Pseudoreplication** xảy ra khi coi các quan sát có chung một đơn vị phụ thuộc là những bản sao độc lập cho mục tiêu suy luận. Nó làm tăng kích thước mẫu danh nghĩa mà không tăng tương ứng thông tin thật.

### 5.1. Dấu hiệu pseudoreplication

- Báo n = 50.000 “người” nhưng bảng có 50.000 **event_id** và chỉ 1.000 user_id.
- Thử nghiệm ngẫu nhiên theo người dùng nhưng kiểm định sự khác biệt trên tất cả các cú click như chúng được randomize riêng.
- Tính p-value trên lượt xem lặp mà không xem người dùng tạo nhiều lượt.
- Lấy các hàng theo thời gian liên tiếp rồi bootstrap từng hàng dù dữ liệu có xu hướng/tự tương quan.
- Phân tích nhiều đơn từ cùng nhà cung cấp mà không tính đến ảnh hưởng chung của nhà cung cấp.

Không phải cứ có lặp là phải bỏ dữ liệu: có thể sử dụng **mọi quan sát** nếu mô hình phương sai và đơn vị suy luận xử lý đúng sự phụ thuộc.

## 6. Từ covariance đến công thức design effect

Giả sử có \(G\) cụm độc lập, mỗi cụm gồm đúng \(m\) quan sát, tổng \(N=Gm\). Mọi quan sát có cùng phương sai \(\sigma^2\); hai quan sát khác nhau **trong cùng cụm** có tương quan nội cụm \(\rho\), còn hai quan sát **khác cụm** được xem độc lập.

Khi đó, với trung bình của N dòng:

\[
\bar Y=\frac{1}{N}\sum_{g=1}^{G}\sum_{j=1}^{m}Y_{gj}.
\]

Theo công thức phương sai của tổng có covariance:

\[
\operatorname{Var}\left(\sum_iY_i\right)
=
\sum_i\operatorname{Var}(Y_i)
+
2\sum_{i<j}\operatorname{Cov}(Y_i,Y_j).
\]

Vì mỗi cụm có \(m(m-1)/2\) cặp khác nhau, và covariance của một cặp trong cụm là \(\rho\sigma^2\):

\[
\operatorname{Var}(\bar Y)
=
\frac{\sigma^2}{N}
\left[1+(m-1)\rho\right].
\]

So với mô hình N quan sát độc lập có phương sai \(\sigma^2/N\), **design effect** trong mô hình cụm đều này là:

\[
\boxed{\mathrm{DEFF}=1+(m-1)\rho}.
\]

Ở đây \(\rho\) được gọi là **intraclass correlation coefficient (ICC)** trong mô hình trao đổi được (*exchangeable correlation*). Nó diễn tả mức tương quan chung giữa hai quan sát bất kỳ của cùng một cụm.

Từ DEFF:

\[
SE_{\mathrm{cluster}}
=
SE_{\mathrm{independent}}\sqrt{\mathrm{DEFF}},
\]

và có thể định nghĩa **cỡ mẫu hiệu dụng xấp xỉ**:

\[
\boxed{n_{\mathrm{eff}}\approx\frac{N}{\mathrm{DEFF}}}.
\]

Đây là cách **quy đổi mức chính xác của trung bình** thành số quan sát độc lập tương đương trong mô hình cụ thể, **không phải số người dùng thật** và không thay thế phân tích theo đúng thiết kế.

### Điều kiện và giới hạn của công thức

Công thức \(1+(m-1)\rho\) có các điều kiện quan trọng:

- Mọi cụm được giả định có **cùng số dòng m**.
- Mỗi dòng có phương sai tương đương và tương quan cặp trong cụm giống nhau.
- Các cụm được giả định độc lập.
- Đại lượng quan tâm là **trung bình các dòng với trọng số bằng nhau** trong mô hình ấy.
- Khi \(\rho>0\), DEFF > 1 với m>1; khi \(\rho=0\), DEFF = 1.
- Tương quan âm trong một cấu trúc hợp lệ có thể cho DEFF < 1, nhưng \(\rho\) không thể tùy ý âm lớn vì ma trận covariance phải hợp lệ.
- Với **cụm không đều**, thiết kế có trọng số, phân tầng, cụm nhiều tầng hoặc sai số đo khác nhau, phải dùng công thức/ước lượng phù hợp hơn; không lấy n_eff đơn giản làm toàn bộ phương pháp suy luận.


## 7. Ví dụ định lượng: 100 người dùng, 1.000 sự kiện và ICC = 0,2

Giả sử có **100 người dùng độc lập giữa người dùng**, mỗi người có đúng **10 sự kiện**; tổng cộng **1.000 sự kiện**. Kết quả của một sự kiện là 0 hoặc 1, tỷ lệ quan sát \(\hat p=0,50\). Để minh họa, giả định các quan sát trong cùng người dùng có ICC \(\rho=0,20\), các cụm đều nhau và điều kiện của phần 6 phù hợp.

**Design effect:**

\[
\mathrm{DEFF}=1+(10-1)\times0{,}20
=\boxed{2{,}8}.
\]

**Cỡ mẫu hiệu dụng tương đương cho trung bình sự kiện:**

\[
n_{\mathrm{eff}}\approx\frac{1.000}{2{,}8}
\approx\boxed{357{,}14}.
\]

**SE theo mô hình độc lập và mô hình cụm:**

\[
SE_{\mathrm{naive}}
=\sqrt{\frac{0{,}50(1-0{,}50)}{1.000}}
\approx0{,}01581
=\boxed{1{,}58\text{ điểm phần trăm}},
\]

\[
SE_{\mathrm{cluster}}
=0{,}01581\sqrt{2{,}8}
\approx0{,}02646
=\boxed{2{,}65\text{ điểm phần trăm}}.
\]

Biên xấp xỉ 95%:

- Coi 1.000 dòng độc lập: \(1{,}96\times0{,}01581\approx\) **±3,10 điểm phần trăm**.
- Có ICC = 0,2 và các giả định nêu trên: \(1{,}96\times0{,}02646\approx\) **±5,19 điểm phần trăm**.

| Đại lượng | Giả định độc lập | Mô hình phụ thuộc theo người dùng |
| --- | ---: | ---: |
| Dòng sự kiện | 1.000 | 1.000 |
| Người dùng | 100 | 100 |
| Design effect | 1,00 | **2,80** |
| n hiệu dụng xấp xỉ | 1.000 | **357,14** |
| SE tỷ lệ xấp xỉ | 1,58 pp | **2,65 pp** |
| Biên 95% xấp xỉ | ±3,10 pp | **±5,19 pp** |

Không có dòng dữ liệu nào thay đổi; điều thay đổi là **cách tính mức độ chắc chắn**. Số n hiệu dụng **357 không phải số người dùng thực tế**; vẫn chỉ có **100 người dùng**. Đây là minh họa theo ICC giả định, **không phải khoảng tin cậy đã được ước lượng từ nguồn thực**.

Với dữ liệu sản xuất, cần kiểm tra số cụm, kích thước từng cụm, mức độ phụ thuộc và phương pháp ước lượng phù hợp. Đừng chỉ thay N bằng \(n_{\mathrm{eff}}\) trong mọi công thức để khẳng định đã giải quyết đầy đủ tương quan.

## 8. Hai KPI và cụm không đều: chọn đại lượng đích trước khi điều chỉnh SE

Trên hệ thống thực, một khách có thể có một sự kiện, người khác có hàng trăm. Với hai người dùng giả định:

- **U1:** 1 sự kiện, 1 thành công → tỷ lệ theo U1 = 100%.
- **U2:** 9 sự kiện, 1 thành công → tỷ lệ theo U2 ≈ 11,11%.

**Tỷ lệ theo sự kiện**:

\[
\hat p_{\mathrm{event}}=\frac{1+1}{1+9}
=\frac{2}{10}=\boxed{20\%}.
\]

**Trung bình tỷ lệ theo người dùng**, mỗi người ngang trọng số:

\[
\hat p_{\mathrm{average\ user}}
=\frac{100\%+11{,}11\%}{2}
\approx\boxed{55{,}56\%}.
\]

Cả hai đúng phép tính nhưng khác **mục tiêu**:

| KPI | Ai có trọng số cao? | Câu hỏi |
| --- | --- | --- |
| Tổng số event thành công / tổng event | Người có nhiều event | Một event bất kỳ thành công với tỷ lệ bao nhiêu? |
| Trung bình của tỷ lệ từng người | Mỗi người trọng số bằng nhau | Trải nghiệm tỷ lệ trung bình của một người là bao nhiêu? |
| Số người có ít nhất một thành công / tổng người | Mỗi người một kết quả nhị phân | Bao nhiêu người đã chuyển đổi? |

**Điều chỉnh SE không sửa được KPI có mẫu số sai.** Chọn người, yêu cầu hay sự kiện làm đơn vị trước, sau đó mới xác định cách đo bất định.

### 8.1. Cụm có số dòng không bằng nhau

Nếu số sự kiện mỗi người rất khác nhau, chỉ thay m trong \(1+(m-1)\rho\) bằng kích thước cụm trung bình có thể đánh giá sai phương sai. Trong một số thiết kế thỏa giả định phù hợp, có dạng xấp xỉ:

\[
\mathrm{DEFF}\approx
1+\left[(1+CV_m^2)\bar m-1\right]\rho,
\]

trong đó \(CV_m\) là độ lệch chuẩn kích thước cụm chia cho giá trị trung bình. **Đây không phải công thức phổ quát** cho mọi KPI, trọng số, thiết kế nhiều tầng và phân phối cụm.

Cần xem **phân phối số sự kiện trên mỗi người**, mục tiêu là trung bình người hay trung bình event, và sử dụng mô hình hoặc suy luận theo thiết kế cho phù hợp. Một vài người phát sinh quá nhiều event có thể chi phối cả KPI lẫn phương sai.

### 8.2. ICC không phải hằng số được biết chính xác

ICC có thể khác theo kỳ, nhóm khách, loại event, cửa sổ quan sát, thang đo và nguồn. ICC được ước lượng cũng có sai số. Khi lập kế hoạch, nên kiểm tra các kịch bản hợp lý như 0; 0,1; 0,2 và các giá trị khác nếu có bằng chứng. Không nên coi ICC lấy từ một nhóm rất nhỏ là chân lý cho mọi cohort.

## 9. Phân tầng và lấy mẫu theo cụm là hai thiết kế khác nhau

### 9.1. Lấy mẫu phân tầng

Với **stratified sampling**, ta chia quần thể thành các tầng, chẳng hạn khách mới/quay lại hoặc vùng địa lý, rồi chọn mẫu trong từng tầng.

Lợi ích có thể là:

- Bảo đảm nhóm quan trọng đều có mặt.
- Tăng độ chính xác nếu phân tầng được thiết kế phù hợp.
- Có số lượng để mô tả từng nhóm.
- Cho phép tính tỷ lệ quần thể với trọng số dựa trên xác suất chọn mẫu hoặc cơ cấu đích.

Ví dụ, nếu khách mới chiếm 20% toàn bộ người dùng nhưng được lấy 50% trong khảo sát, tỷ lệ toàn bộ **không được tính bằng trung bình không trọng số** của hai tỷ lệ nhóm, trừ khi câu hỏi cố ý nhắm tới một quần thể 50/50. Cần sử dụng trọng số theo thiết kế và báo nguồn của trọng số.

### 9.2. Lấy mẫu theo cụm

Với **cluster sampling**, ta có thể chọn một số chi nhánh rồi lấy mẫu hoặc toàn bộ khách tại những chi nhánh được chọn. Khách cùng chi nhánh có thể có quy trình và chất lượng dịch vụ giống nhau.

Tăng số khách từ 1.000 lên 5.000 **trong đúng hai chi nhánh** không thay thế được việc lấy thêm chi nhánh khi mục tiêu là suy rộng cho toàn bộ mạng lưới. **Số cụm độc lập** thường là một giới hạn quan trọng của phép suy luận theo cụm.

### 9.3. Thiết kế nhiều tầng và hiệu chỉnh tổng thể hữu hạn

Có thể vừa phân tầng theo khu vực, vừa lấy chi nhánh, rồi lấy người dùng trong chi nhánh. Phương sai khi đó cần xem cả tầng, cụm, trọng số, nonresponse và quy tắc chọn mẫu.

Nếu chọn ngẫu nhiên **không hoàn lại** n đơn vị từ tổng thể hữu hạn N đơn vị, một hiệu chỉnh gần đúng khi n/N lớn là:

\[
FPC\approx\sqrt{1-\frac nN}.
\]

Hiệu chỉnh này chỉ có ý nghĩa theo **khung lấy mẫu và đại lượng đích cụ thể**, không sửa thiên lệch không phản hồi hay tương quan cụm. Nếu muốn suy rộng sang những người dùng hoặc kỳ chưa tồn tại, không được xem “đã quan sát gần hết dân số kỳ này” là không còn độ bất định.

## 10. Thử nghiệm A/B: ngẫu nhiên hóa theo người, phân tích đúng đơn vị

Giả sử tính năng mới được phân bổ ngẫu nhiên **theo user_id**. Mỗi người có thể tạo nhiều phiên và yêu cầu. Outcome chính là: **trong 14 ngày sau phân bổ, người dùng có ít nhất một yêu cầu thành công hay không**.

Quy trình:

1. Gán treatment/đối chứng một lần cho mỗi user_id theo thiết kế.
2. Chốt cohort đủ điều kiện, cửa sổ đo và cách xử lý người dùng chưa đủ 14 ngày.
3. Tổng hợp event thành **một kết quả 0/1 mỗi người**.
4. Tính tỷ lệ theo số **người dùng**, không phải số event.
5. Ước lượng sai số và kiểm định dựa trên đơn vị randomization và cách lấy mẫu.

Ví dụ giả định:

| Nhóm | Người dùng đủ điều kiện | Người có chuyển đổi | Tỷ lệ |
| --- | ---: | ---: | ---: |
| A — đối chứng | 500 | 100 | **20%** |
| B — thử nghiệm | 500 | 125 | **25%** |

Chênh lệch quan sát B − A = **+5 điểm phần trăm**.

Nếu kết quả người dùng được mô hình hóa phù hợp như Bernoulli độc lập giữa người, xấp xỉ SE cho hiệu hai tỷ lệ:

\[
SE(\hat p_B-\hat p_A)
\approx\sqrt{
\frac{0{,}25(0{,}75)}{500}
+\frac{0{,}20(0{,}80)}{500}
}
=\sqrt{0{,}000695}
\approx0{,}02636.
\]

Khoảng dạng chuẩn 95% cho chênh lệch:

\[
0{,}05\ \pm\ 1{,}96(0{,}02636)
\approx[-0{,}0017,\ 0{,}1017],
\]

hay khoảng **−0,17 đến +10,17 điểm phần trăm**. Khoảng này vẫn chứa 0; không đủ cơ sở để nói chắc chắn đã cải thiện chỉ từ số quan sát. Cần thêm kiểm tra randomization, tính đầy đủ dữ liệu, chỉ số bảo vệ và ngưỡng tác động có ý nghĩa kinh doanh.

Nếu 500 người mỗi nhóm tạo tổng cộng 5.000 event mỗi nhóm, **cỡ mẫu cho outcome “người dùng chuyển đổi” vẫn là 500 mỗi nhóm**, không phải 5.000.

### 10.1. Nếu chỉ số ở cấp sự kiện?

Một chỉ số như **tỷ lệ nhấp trên lượt hiển thị** có đơn vị là event, dù người dùng vẫn là đơn vị phân treatment. Khi đó có thể:

- Tính tỷ lệ trên tổng lượt hiển thị nhưng ước lượng phương sai có điều chỉnh cụm **theo user_id**.
- Tổng hợp tỷ lệ nhấp **mỗi người**, rồi so sánh nếu mục tiêu là trung bình người dùng.
- Bootstrap toàn bộ cụm người dùng, không lấy lẻ những lượt nhấp, hoặc dùng phương pháp cluster-robust cho đại lượng tỷ số.
- Xác định trước liệu mức thay đổi số event mỗi người **cũng là một hiệu ứng của treatment** cần phân tích riêng.

Không được dùng hai phương pháp trên lẫn nhau mà không nêu chúng ước lượng **hai đại lượng khác nhau**.

### 10.2. Spillover không thể chữa chỉ bằng cluster SE

Nếu người ở A và B cùng tương tác với một nhà cung cấp, tác động tới một người có thể ảnh hưởng thời gian phản hồi và kết quả của người khác. Khi đó giả định **không can thiệp lẫn nhau** có thể sai.

Cluster-robust SE có thể xử lý cấu trúc phương sai trong một số trường hợp, nhưng **không tự loại được tác động lan truyền giữa nhóm treatment/đối chứng**. Cần cân nhắc thiết kế ngẫu nhiên hóa theo chi nhánh, khu vực hoặc mạng lưới và phương pháp suy luận phù hợp.

## 11. Lập kế hoạch: power, MDE và cỡ mẫu độc lập

**Power** là xác suất phát hiện một hiệu ứng giả định bằng quy tắc kiểm định định trước khi hiệu ứng và mô hình thực sự như giả định. **Minimum detectable effect (MDE)** là mức chênh lệch mà thiết kế có khả năng phát hiện với power kỳ vọng; không phải mức cải thiện chắc chắn xảy ra.

Một công thức **xấp xỉ sơ bộ** cho số người dùng mỗi nhóm của hai tỷ lệ độc lập với cỡ nhóm bằng nhau là:

\[
n_{\mathrm{per\ arm}}
\approx
\frac{2(z_{1-\alpha/2}+z_{1-\beta})^2
\bar p(1-\bar p)}{\delta^2}.
\]

Trong đó:

- \(\alpha\): mức ý nghĩa hai phía; ví dụ 0,05, nên \(z_{1-\alpha/2}\approx1,96\).
- \(1-\beta\): power mục tiêu; ví dụ 80%, nên \(z_{1-\beta}\approx0,84\).
- \(\bar p\): mức tỷ lệ tham chiếu xấp xỉ trung bình hai nhóm.
- \(\delta\): chênh lệch tỷ lệ tuyệt đối cần phát hiện.

Ví dụ muốn phát hiện từ **20% lên 25%**: \(\bar p=0,225\), \(\delta=0,05\):

\[
n_{\mathrm{per\ arm}}\approx
\frac{2(1,96+0,84)^2(0,225)(0,775)}{0,05^2}
\approx\boxed{1.094}.
\]

Đây là **kế hoạch xấp xỉ**, còn tùy kiểm định được chọn, hai phương sai thật, mất mẫu, tỷ lệ nền, điều kiện độc lập và thời điểm dừng. Để kết luận đủ power, cần tính theo thiết kế chính thức.

Nếu outcome là **mỗi người có chuyển đổi hay không**, xấp xỉ trên có nghĩa **1.094 người dùng mỗi nhóm**, không phải 1.094 lượt hiển thị.

### 11.1. Nâng số event có thay thế được nâng số user không?

Với KPI **trung bình event** và cụm đều có design effect xấp xỉ 2, để đạt mức chính xác tương đương **1.094 event độc lập**, có thể cần gần **2.188 event có phụ thuộc** theo mô hình đó. Nhưng không được nhân máy móc cho KPI đã tổng hợp thành **một kết quả người dùng**.

Trong cluster-randomized experiment, còn cần đủ **số cụm** được randomize, kích thước cụm, ICC, tỷ lệ mất mẫu và kiểm định phù hợp khi số cụm ít.

### 11.2. Lợi ích giảm dần khi tăng số dòng trong một cụm

Giữ \(G\) cụm độc lập, mỗi cụm có m event:

\[
n_{\mathrm{eff}}
\approx\frac{Gm}{1+(m-1)\rho}.
\]

Khi ICC dương, nếu chỉ tăng m trong khi giữ G cố định, thông tin mới tăng **ngày càng chậm**. Trong mô hình đặc thù ấy, khi m tiến tới rất lớn:

\[
n_{\mathrm{eff}}\longrightarrow\frac{G}{\rho}
\qquad(\rho>0).
\]

Vì vậy, thu thêm 1.000 sự kiện từ đúng 10 người không tương đương thu dữ liệu từ 1.000 người mới. Kế hoạch tối ưu cần xét chi phí tuyển **cụm mới** và chi phí đo **thêm dòng trong cụm cũ**, tương ứng KPI và nguồn biến thiên.

## 12. Những kiểu phụ thuộc cần xử lý khác nhau

### 12.1. Trước–sau cùng người

Điểm hài lòng trước và sau cải tiến trên **cùng một người** tạo thành cặp. Nếu mục tiêu là thay đổi trung bình, có thể tính **hiệu số từng người** rồi phân tích các hiệu số theo thiết kế. Covariance dương giữa trước/sau có thể giúp hiệu số ổn định hơn. Tuy nhiên, nghiên cứu trước–sau không có nhóm đối chứng vẫn chịu tác động thời gian và thay đổi ngoài can thiệp.

### 12.2. Chuỗi thời gian

Tỷ lệ chuyển đổi hằng ngày có thể có tự tương quan do mùa vụ, xu hướng và chiến dịch. Không bootstrap từng ngày một cách độc lập nếu điều đó phá cấu trúc thời gian.

Các lựa chọn phù hợp tùy mục tiêu có thể gồm mô hình chuỗi thời gian, **HAC standard errors** trong điều kiện áp dụng, **block bootstrap** và kiểm tra xu hướng/điểm gãy. Không nên gán một ICC đồng nhất theo người dùng cho một chuỗi có tương quan thay đổi theo **độ trễ**.

### 12.3. Phụ thuộc theo nhiều chiều

Một yêu cầu có thể thuộc **một user_id** và **một listing_id**. Các yêu cầu cùng khách có đặc điểm chung; các yêu cầu tới cùng tài sản cũng có đặc điểm chung. Cluster theo user_id chưa chắc xử lý hết phụ thuộc theo tài sản. Có thể cần **multi-way clustering** hoặc mô hình phân cấp thích hợp.

### 12.4. Ảnh hưởng mạng lưới

Người được bạn bè giới thiệu có thể chịu ảnh hưởng của hành vi người giới thiệu. Sự phụ thuộc có thể vượt qua ranh giới cụm. Việc phân bổ treatment, định nghĩa quần thể và giả định lan truyền phải được xem xét từ **thiết kế**, không chỉ sửa SE sau khi có kết quả.


## 13. Python: mô phỏng các quan sát phụ thuộc trong cùng người dùng

Đoạn Python này sinh **dữ liệu giả định**, không truy cập nguồn thực. Ta mô phỏng 100 người dùng, mỗi người có 10 sự kiện. Mỗi người có xác suất thành công riêng được lấy từ phân phối **Beta(2,2)**; các hành động là Bernoulli độc lập **có điều kiện theo xác suất riêng của người**, nhưng có tương quan dương khi xét không điều kiện trong cùng một người.

Với mô hình Beta–Bernoulli này, trung bình xác suất thành công trong quần thể là 0,5 và ICC lý thuyết của hai sự kiện cùng người bằng:

\[
\rho=\frac{1}{2+2+1}=\boxed{0{,}2}.
\]

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(2027)

n_users = 100
events_per_user = 10
ids = np.repeat(np.arange(n_users), events_per_user)

# Mỗi người có mức xác suất thành công riêng.
p_user = rng.beta(2, 2, size=n_users)

# Từng event được sinh có điều kiện theo p_user.
success = rng.binomial(
    n=1,
    p=np.repeat(p_user, events_per_user),
)

events = pd.DataFrame({
    "user_id": ids,
    "success": success,
})

assert len(events) == 1000
assert events["user_id"].nunique() == 100
assert events.groupby("user_id").size().eq(10).all()

event_rate = events["success"].mean()
naive_se = np.sqrt(
    event_rate * (1 - event_rate) / len(events)
)

# Bởi các cụm đều có 10 event, trung bình theo người
# bằng trung bình theo event.
user_rates = events.groupby("user_id")["success"].mean()
assert np.isclose(event_rate, user_rates.mean())

# SE theo biến thiên 100 cụm được giả định độc lập.
user_based_se = (
    user_rates.std(ddof=1) / np.sqrt(len(user_rates))
)

icc_model = 1 / (2 + 2 + 1)
deff = 1 + (events_per_user - 1) * icc_model
effective_n = len(events) / deff
model_based_se = np.sqrt(
    event_rate * (1 - event_rate) * deff / len(events)
)

print("Số event:", len(events))
print("Số user:", len(user_rates))
print("Tỷ lệ quan sát:", round(event_rate, 4))
print("SE giả định event độc lập:", round(naive_se, 4))
print("SE theo người dùng:", round(user_based_se, 4))
print("DEFF lý thuyết:", deff)
print("n hiệu dụng xấp xỉ:", round(effective_n, 2))
print("SE theo DEFF lý thuyết:", round(model_based_se, 4))
~~~

**Cách hiểu:**

- N = **1.000 event**, G = **100 user**.
- DEFF theo **mô hình giả định** bằng **2,8**; n hiệu dụng xấp xỉ **357,14**.
- **naive_se** coi các event độc lập.
- **user_based_se** dùng độ phân tán giữa **100 tỷ lệ user**, phù hợp với ví dụ cụm cùng kích thước nếu các user độc lập.
- **model_based_se** sử dụng ICC lý thuyết; nó không nhất thiết bằng đúng SE thực nghiệm ở một mẫu sinh ngẫu nhiên.
- Tỷ lệ thực nghiệm thường **không đúng chính xác 0,5**, dù kỳ vọng quần thể bằng 0,5.

Không nên đặt một kiểm tra kiểu “user_based_se bắt buộc lớn hơn naive_se trong mọi lần chạy”; trong một mẫu hữu hạn, các ước lượng vẫn có biến động ngẫu nhiên.

## 14. Bootstrap theo cụm: lấy lại người dùng và tất cả event của họ

**Bootstrap** lấy mẫu có hoàn lại từ các đơn vị phù hợp rồi tính lại đại lượng nhiều lần để đánh giá phân phối ước lượng. Khi những sự kiện cùng người phụ thuộc nhau, không nên bootstrap 1.000 sự kiện rời rạc như các bản ghi độc lập.

Với cụm đều ở phần 13, ta có thể resample **100 tỷ lệ người dùng**. Mỗi tỷ lệ đại diện cho tất cả sự kiện của một người:

~~~python
# Chạy tiếp sau mã Python của phần 13.
B = 3000
values = user_rates.to_numpy()

bootstrap_indices = rng.integers(
    0, len(values),
    size=(B, len(values)),
)
bootstrap_rates = values[bootstrap_indices].mean(axis=1)

bootstrap_se = bootstrap_rates.std(ddof=1)
ci_lower, ci_upper = np.percentile(
    bootstrap_rates, [2.5, 97.5]
)

print("Bootstrap SE theo user:", round(bootstrap_se, 4))
print(
    "Percentile interval xấp xỉ 95%:",
    round(ci_lower, 4),
    round(ci_upper, 4),
)
~~~

Đây là cách tính **minh họa** khi người dùng là các cụm độc lập và số event/cụm bằng nhau. Percentile interval không bảo đảm độ bao phủ 95% tuyệt đối trong mọi thiết kế; đặc biệt khi số cụm nhỏ, tỷ lệ gần biên 0/1 hoặc có mẫu phân tầng và trọng số.

### 14.1. Tỷ lệ event khi số sự kiện mỗi người không bằng nhau

Nếu KPI là **tổng thành công / tổng event**, cần bootstrap các **tử số và mẫu số của từng người** rồi tính tỷ số tổng, không thay bằng trung bình tỷ lệ người dùng.

~~~python
clusters = (
    events.groupby("user_id", sort=True)
    .agg(
        successes=("success", "sum"),
        trials=("success", "size"),
    )
)

successes = clusters["successes"].to_numpy()
trials = clusters["trials"].to_numpy()
G = len(clusters)

B = 3000
draws = rng.integers(0, G, size=(B, G))

boot_num = successes[draws].sum(axis=1)
boot_den = trials[draws].sum(axis=1)
boot_event_rate = boot_num / boot_den

original_event_rate = successes.sum() / trials.sum()
print("Tỷ lệ event gốc:", original_event_rate)
print(
    "Khoảng percentile theo cụm:",
    np.percentile(boot_event_rate, [2.5, 97.5]),
)
~~~

Mỗi lần một user_id được lấy lại, toàn bộ tử số và mẫu số của người đó được đưa vào. Mẫu này bảo toàn cụm trong phép lấy lại, nhưng **không tự phù hợp với lấy mẫu có trọng số, phân tầng hoặc nhiều giai đoạn**; cần kỹ thuật phương sai đúng thiết kế khi có các yếu tố đó.

### 14.2. Số lần bootstrap không thay thế số cụm

Tăng từ 3.000 lên 30.000 lượt bootstrap có thể giảm độ nhiễu Monte Carlo của thuật toán, nhưng **không thêm thông tin về những người dùng chưa quan sát**. Nếu chỉ có 5 chi nhánh được chọn, việc resample 5 chi nhánh hàng nghìn lần không tự làm suy luận đáng tin như có 500 chi nhánh độc lập.

Trong thử nghiệm A/B randomize theo người, nên bootstrap người dùng theo **từng nhánh**, phù hợp cấu trúc randomization; không được trộn hai nhánh tùy tiện.

## 15. R: tính SE và bootstrap theo người dùng

R cũng có thể tái hiện mô hình Beta–Bernoulli. Dù dùng cùng seed, Python và R không nhất thiết sinh ra cùng dữ liệu do cách triển khai bộ sinh ngẫu nhiên khác nhau.

~~~r
set.seed(2027)

n_users <- 100L
m <- 10L
user_id <- rep(seq_len(n_users), each = m)
p_user <- rbeta(n_users, shape1 = 2, shape2 = 2)

success <- rbinom(
  n_users * m,
  size = 1,
  prob = rep(p_user, each = m)
)

events <- data.frame(
  user_id = user_id,
  success = success
)

stopifnot(
  nrow(events) == 1000L,
  length(unique(events$user_id)) == 100L
)

p_hat <- mean(events$success)
naive_se <- sqrt(
  p_hat * (1 - p_hat) / nrow(events)
)

user_rates <- tapply(
  events$success,
  events$user_id,
  mean
)

user_based_se <- sd(as.numeric(user_rates)) /
  sqrt(length(user_rates))

rho <- 1 / (2 + 2 + 1)
deff <- 1 + (m - 1) * rho
n_eff <- nrow(events) / deff

print(list(
  n_events = nrow(events),
  n_users = length(user_rates),
  observed_rate = p_hat,
  naive_se = naive_se,
  user_based_se = user_based_se,
  deff = deff,
  n_effective = n_eff
))

# Bootstrap 100 người dùng, mỗi người mang 10 event.
B <- 3000L
boot_rates <- replicate(
  B,
  mean(sample(
    as.numeric(user_rates),
    size = n_users,
    replace = TRUE
  ))
)
print(quantile(boot_rates, probs = c(0.025, 0.975)))
~~~

Dữ liệu mô phỏng cần **tự thực thi và so sánh** trên máy người học. Đừng điền một giá trị giả tạo cho SE thực nghiệm; chỉ có các số **theo thiết kế mô hình** như ICC 0,2, DEFF 2,8, n hiệu dụng khoảng 357 là cố định theo ví dụ.

Nếu dữ liệu có cụm đa cấp, trọng số khảo sát hoặc đơn vị randomization khác, việc chỉ tính tỷ lệ người dùng và SE đơn giản có thể không phù hợp. Trong công việc thực, lựa chọn giữa survey estimators, clustered inference, mô hình phân cấp hoặc phương pháp thử nghiệm cần bám theo thiết kế và đại lượng đích.

## 16. Kiểm tra dữ liệu trước khi tin vào sai số chuẩn

Một công thức SE đúng vẫn có thể cho câu trả lời vô nghĩa nếu dữ liệu sai grain hoặc kết quả chưa được đối soát.

| Vấn đề | Hậu quả có thể xảy ra | Kiểm tra |
| --- | --- | --- |
| user_id thiếu hoặc một người có nhiều ID | Đếm sai số cụm | Đối chiếu định danh và tỷ lệ thiếu |
| Event retry, trùng event_id | N bị nhân giả | Kiểm tra khóa event theo phạm vi nguồn |
| JOIN một–nhiều giữa event và thuộc tính | Nhân dòng hoặc đếm kép thành công | Đếm trước/sau JOIN, kiểm tra grain |
| Dữ liệu test/bot | Một số cụm cực lớn | Lọc theo chính sách và báo số bị loại |
| Người chưa đủ cửa sổ chuyển đổi | Outcome bị gán 0 sớm | Chốt kỳ và độ trưởng thành |
| Tracking thiếu tập trung ở thiết bị | Lệch KPI và khác biệt nhóm | Đối soát server và nguồn sự kiện |
| Một số cụm có khối lượng rất lớn | KPI theo event bị chi phối mạnh | Phân phối số event trên mỗi user |
| Nhiều chiều phụ thuộc | SE theo một cụm vẫn thiếu điều chỉnh | Kiểm tra user, tài sản, khu vực, thời gian |
| Biến treatment bị thay giữa event | Phân loại nhánh không nhất quán | So với phân bổ randomization ban đầu |
| Mốc thời gian sai | Sai cohort, cửa sổ và thứ tự | Chuẩn hóa timezone, event/ingest time |
| Snapshot được cập nhật sau khi chốt | Lần chạy lại cho số khác | Ghi as-of và phiên bản nguồn |
| Gửi bảng ID cá nhân ra ngoài quyền | Rủi ro quyền riêng tư | Báo phân phối tổng hợp thay vì ID thô |

Ví dụ kiểm tra số dòng mỗi user bằng pandas:

~~~python
if events["user_id"].isna().any():
    raise ValueError("Có sự kiện thiếu user_id")
if events["success"].isna().any():
    raise ValueError("Có kết quả chưa xác minh")
if not events["success"].isin([0, 1]).all():
    raise ValueError("success phải là 0 hoặc 1")

sizes = events.groupby("user_id").size()

print("Số event:", len(events))
print("Số user:", sizes.size)
print("Min event/user:", int(sizes.min()))
print("Median event/user:", sizes.median())
print("Max event/user:", int(sizes.max()))
print("Năm cụm lớn nhất:")
print(sizes.sort_values(ascending=False).head())
~~~

Nếu đang đo **tỷ lệ người có ít nhất một chuyển đổi**, cần thêm bước tạo **một dòng mỗi user_id**, chứ không chỉ áp dụng sai số chuẩn cụm trên tỷ lệ event.

Các biểu đồ và bảng nên dùng số lượng tổng hợp khi chia sẻ rộng. Thông tin ID và dữ liệu cấp cá nhân phải ở vùng được phân quyền phù hợp.


## 17. Trình bày kết quả cho người ra quyết định

Một báo cáo chỉ ghi “tỷ lệ 50%, N=1.000, CI 95% là 46,9–53,1%” có thể dẫn tới kết luận sai nếu không nói **N là event hay user**, có phụ thuộc ra sao và khoảng tin cậy được tính theo cách nào.

Với ví dụ phần 7, cách diễn giải phù hợp hơn:

> “Trong dữ liệu **giả định**, có 1.000 sự kiện từ 100 người dùng, mỗi người 10 sự kiện, tỷ lệ thành công quan sát giả sử là 50%. Nếu coi các event độc lập, biên dạng chuẩn 95% xấp xỉ ±3,10 điểm phần trăm. Tuy nhiên, với mô hình cụm đều và ICC giả định 0,20, design effect bằng 2,8; biên sai số xấp xỉ theo mô hình là ±5,19 điểm phần trăm. Kết quả cho thấy mức chắc chắn bị đánh giá quá cao nếu bỏ qua phụ thuộc. Trước khi áp dụng trên dữ liệu thực, cần ước lượng phương sai theo cấu trúc cụm và kiểm tra tính đại diện.”

Đoạn này nêu rõ:

- KPI và **đơn vị** là tỷ lệ trên sự kiện.
- **Số event** và **số người dùng** không bị đánh đồng.
- ICC 0,20 là **giả định minh họa**, không phải giá trị đã đo.
- Khoảng sai số là **xấp xỉ có điều kiện**, không phải độ đúng tuyệt đối.
- Những kiểm tra tiếp theo cần làm để dùng số liệu cho quyết định thật.

### 17.1. Bảng báo cáo tối thiểu

| Trường | Cần trình bày |
| --- | --- |
| Mục tiêu | Tỷ lệ event, tỷ lệ user, trung bình mỗi user hay hiệu ứng A/B? |
| Quần thể | Ai đủ điều kiện, cohort và cửa sổ đo nào? |
| Đơn vị | Event, request, user, listing hoặc cluster nào? |
| Số lượng | N dòng, G cụm, phân phối số dòng/cụm |
| Ước lượng | Tỷ lệ, trung bình hoặc hiệu hai nhóm; tử số/mẫu số |
| Độ bất định | SE, CI hoặc phép kiểm định, kèm phương pháp và giả định |
| Phụ thuộc | ICC hoặc cấu trúc lặp được giả định/ước lượng |
| Thiết kế | Lấy mẫu, phân tầng, trọng số, randomization, as-of |
| Kiểm tra chất lượng | Missing, trùng, dữ liệu đến muộn và nhóm bị loại |
| Giới hạn | Có thể suy rộng cho ai, vấn đề nào chưa giải quyết? |
| Hành động | Cần thêm người/cụm, kiểm tra nguồn hay làm thử nghiệm nào? |

### 17.2. Một kết luận “không có ý nghĩa thống kê” chưa phải “không có tác động”

Trong A/B, kết quả không đạt ngưỡng ý nghĩa có thể do:

- Hiệu ứng thật nhỏ hoặc bằng 0.
- Mẫu chưa đủ số **đơn vị độc lập**.
- Outcome có biến động cao.
- Cấu trúc cụm làm SE lớn hơn dự kiến.
- Mô hình không thích hợp hoặc tracking có vấn đề.
- Hiệu ứng chỉ xuất hiện ở một phân khúc, nhưng phân tích khám phá này cần kiểm chứng riêng.

Không nên “chữa” bằng cách đổi đơn vị từ user sang event để p-value nhỏ đi. Cần xem **khoảng tin cậy và mức hiệu ứng có ý nghĩa kinh doanh**, cũng như điều kiện dừng và kế hoạch phân tích ban đầu.

### 17.3. Một kết luận “rất có ý nghĩa thống kê” cũng có thể sai

Nếu đếm 1.000.000 event của 100 người và dùng công thức Bernoulli độc lập, sai số chuẩn có thể nhỏ đến mức gần như mọi khác biệt nhỏ đều “có ý nghĩa”, mặc dù không có tương ứng một triệu nguồn biến thiên độc lập.

Đồng thời, **dữ liệu lớn vẫn có thể thiên lệch** do nguồn, cách chọn mẫu hoặc cách gán treatment. Vì vậy cần kết hợp kiểm tra **mức khác biệt, số đơn vị độc lập, cơ chế lấy mẫu, độ bất định, tính hợp lệ nguồn và ý nghĩa kinh doanh**.

## 18. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi số dòng = số quan sát độc lập | SE nhỏ giả, p-value thiếu tin cậy | Báo cả N và số đơn vị/cụm |
| Randomize theo user nhưng phân tích event như độc lập | Pseudoreplication | Tổng hợp theo user hoặc suy luận điều chỉnh cụm |
| Nhầm tỷ lệ theo user với tỷ lệ theo event | Trả lời sai câu hỏi KPI | Chốt mẫu số và trọng số trước |
| Dùng DEFF cho dữ liệu cụm không đều như một công thức chính xác | Sai độ bất định | Xem phân phối m và dùng phương pháp đúng thiết kế |
| Dùng ICC giả định mà không ghi nguồn | Độ chính xác dự kiến thiếu cơ sở | Nêu kịch bản ICC, dữ liệu pilot và độ nhạy |
| Dùng 1.000 lần bootstrap event rời | Phá cấu trúc phụ thuộc | Resample cụm đầy đủ hoặc thiết kế bootstrap thích hợp |
| Bootstrap 50.000 lần nhưng chỉ có 4 cụm | Tạo cảm giác chắc chắn giả | Coi số cụm là giới hạn và cân nhắc phương pháp mẫu nhỏ |
| Dùng cluster-robust khi chỉ có rất ít cụm mà không điều chỉnh | Sai số và p-value có thể không đáng tin | Cân nhắc hiệu chỉnh mẫu nhỏ/thiết kế khác |
| Cho rằng phụ thuộc luôn làm SE lớn hơn | Sai với dữ liệu cặp và một số thiết kế | Xác định đại lượng và covariance trong công thức phương sai |
| Lấy mẫu rất nhiều nhưng từ một nguồn lệch | Thiên lệch không được sửa | Xem coverage, nonresponse và trọng số |
| Đếm nhiều lần một yêu cầu do JOIN | Phóng đại số mẫu và méo KPI | Kiểm tra grain, khóa và đối soát JOIN |
| Coi mất log là kết quả thất bại | Sai KPI theo nhóm | Phân biệt chưa biết với thất bại đã xác minh |
| Không báo số cụm hay kích thước cụm | Người đọc không kiểm được độ tin cậy | Xuất N, G và phân phối số dòng/cụm |
| Tính power theo số event dù KPI user-level | Kế hoạch thiếu người dùng | Lập kế hoạch theo đơn vị outcome và randomization |
| Có spillover nhưng chỉ sửa SE | Chưa xử lý thiên lệch thiết kế | Xem lại đơn vị randomization và giả định can thiệp |
| Tính SE ngày như độc lập dù có tự tương quan | CI có thể sai | Xử lý cấu trúc chuỗi thời gian |
| Dùng thống kê trong cohort hiện tại để khẳng định chắc chắn kỳ sau | Suy rộng vượt bằng chứng | Phân biệt tổng thể đang có và biến thiên tương lai |

## 19. Bài tập áp dụng: nhiều event nhưng độ chính xác tăng bao nhiêu?

*Tình huống hoàn toàn giả định và độc lập với ví dụ trước, chỉ phục vụ bài tập tự tính. Không cộng dồn các bộ số giữa các phần.*

Một nhóm dữ liệu thu thập:

- **80 người dùng** đủ điều kiện, giả định độc lập giữa người dùng.
- Mỗi người dùng phát sinh đúng **5 sự kiện** đo một outcome 0/1.
- Tổng cộng **400 sự kiện**.
- Tỷ lệ thành công quan sát trên sự kiện là **40%**.
- Để lập kế hoạch độ bất định, nhóm **giả định** ICC giữa hai sự kiện cùng người dùng là \(\rho=0,25\).
- Các cụm bằng nhau, phương sai các dòng tương đương và giả định DEFF ở phần 6 được dùng như mô hình minh họa.
- Mục tiêu KPI là **tỷ lệ theo sự kiện**, không phải tỷ lệ người có ít nhất một thành công.

### Câu hỏi

1. Tính design effect \(\mathrm{DEFF}=1+(m-1)\rho\).
2. Tính \(n_{\mathrm{eff}}=N/\mathrm{DEFF}\); phân biệt nó với số **80 người dùng**.
3. Tính SE của tỷ lệ 40% nếu **coi 400 event độc lập**.
4. Tính SE xấp xỉ có điều chỉnh DEFF và biên dạng chuẩn 95% tương ứng.
5. Nếu muốn **giảm một nửa SE** nhưng giữ m=5, ICC=0,25 và tỷ lệ nền không đổi, cần tăng số người dùng độc lập lên khoảng bao nhiêu?
6. Nếu không thêm người dùng mà thu **20 event/người** từ đúng 80 người, số event tăng lên bao nhiêu? DEFF và n hiệu dụng theo mô hình là bao nhiêu? SE có giảm một nửa không?
7. Trong dữ liệu thực, tại sao không thể chỉ lấy \(n_{\mathrm{eff}}\) thay N trong mọi phương pháp kiểm định?
8. Nếu mỗi người có số event khác nhau, tỷ lệ **tổng thành công / tổng event** có bằng **trung bình tỷ lệ người dùng** không?
9. Thiết kế một quy trình bootstrap ngắn để ước lượng bất định của tỷ lệ theo event khi mỗi người có số event khác nhau.
10. Nếu nhân viên phát hiện 20% sự kiện Android bị mất log kết quả, nên kiểm tra gì trước khi tin vào SE đã tính?

### Tự đối chiếu và lời giải

**Câu 1 — Design effect.**

\[
\mathrm{DEFF}=1+(5-1)\times0{,}25
=1+1=\boxed{2}.
\]

**Câu 2 — Cỡ mẫu hiệu dụng.**

\[
n_{\mathrm{eff}}=\frac{400}{2}=\boxed{200}.
\]

**200** là số quan sát độc lập **tương đương về mức chính xác của trung bình event dưới mô hình**, không phải số người dùng. Có **80 user** thật.

**Câu 3 — SE ngây thơ theo event.**

\[
SE_{\mathrm{naive}}
=\sqrt{\frac{0{,}4\times0{,}6}{400}}
=\sqrt{0{,}0006}
\approx0{,}02449
=\boxed{2{,}45\text{ pp}}.
\]

Biên dạng chuẩn 95% xấp xỉ:

\[
1{,}96\times0{,}02449\approx\boxed{4{,}80\text{ pp}}.
\]

**Câu 4 — SE điều chỉnh cụm.**

\[
SE_{\mathrm{cluster}}
=0{,}02449\sqrt2
\approx0{,}03464
=\boxed{3{,}46\text{ pp}}.
\]

Biên 95% gần đúng:

\[
1{,}96\times0{,}03464\approx\boxed{6{,}79\text{ pp}}.
\]

Với cùng tỷ lệ 40%, khoảng dạng chuẩn minh họa lần lượt xấp xỉ **[35,20%, 44,80%]** nếu giả độc lập và **[33,21%, 46,79%]** theo mô hình cụm. Đây là **xấp xỉ có điều kiện**, không phải khoảng tin cậy được kiểm chứng trên dữ liệu thật.

**Câu 5 — Giảm một nửa SE.** Nếu mô hình và tỷ lệ nền giữ nguyên, cần tăng **n hiệu dụng lên bốn lần**. Với m=5 và DEFF=2 không đổi, số cụm/người từ **80 tăng lên khoảng 320 người dùng**; số event tương ứng từ 400 lên **1.600**, n hiệu dụng từ 200 lên 800.

**Câu 6 — Chỉ tăng event/người.**

Với **80 người × 20 event**, N = **1.600**, nhưng:

\[
\mathrm{DEFF}_{20}
=1+(20-1)\times0{,}25
=\boxed{5{,}75},
\]

\[
n_{\mathrm{eff},20}
=\frac{1.600}{5{,}75}
\approx\boxed{278{,}26}.
\]

Nếu vẫn giả định \(\hat p=0,40\):

\[
SE_{20}\approx
\sqrt{\frac{0{,}4\times0{,}6}{278{,}26}}
\approx0{,}02937
=\boxed{2{,}94\text{ pp}}.
\]

SE giảm từ khoảng **3,46 pp** xuống **2,94 pp**, **không giảm một nửa** dù số event tăng bốn lần. Lợi ích thêm event từ các cụm cũ bị giới hạn bởi ICC dương.

**Câu 7 — Giới hạn n hiệu dụng.** N hiệu dụng được quy đổi cho một đại lượng và mô hình phương sai cụ thể. Khi cụm không đều, có trọng số, số cụm ít, nhiều chiều phụ thuộc hoặc outcome phức tạp, cần phương pháp phương sai/kiểm định phù hợp; không tự động thay N trong mọi công thức.

**Câu 8 — Hai tỷ lệ.** Thường **không bằng nhau** khi số event/người khác nhau. Tỷ lệ event gán trọng số theo số event mỗi người; trung bình tỷ lệ người gán trọng số bằng nhau cho từng user.

**Câu 9 — Bootstrap theo cụm.** Tổng hợp mỗi user thành cặp **(số thành công, số event)**, lấy lại 80 user có hoàn lại, mỗi user được chọn mang theo toàn bộ hai tổng, tính \(\sum\mathrm{success}/\sum\mathrm{events}\), lặp nhiều lần và xem phân phối. Cần điều chỉnh phương pháp nếu thiết kế gốc không phải chọn các user độc lập, đồng xác suất.

**Câu 10 — Thiếu log.** Kiểm tra tỷ lệ và nguyên nhân mất kết quả theo user, thiết bị, thời gian và trạng thái; đối chiếu nguồn server, phân biệt “thất bại đã xác minh” với “chưa biết”, đánh giá độ nhạy và đối tượng bị loại. **SE nhỏ không thể sửa thiên lệch đo lường** tập trung ở một nhóm.

## 20. Checklist trước khi dùng cỡ mẫu để khẳng định độ chính xác

- [ ] Đã chốt đại lượng đích là tỷ lệ theo **user**, **request**, **event** hay trung bình trên cụm.
- [ ] Đã xác định **đơn vị quan sát, đơn vị lấy mẫu, đơn vị randomization và đơn vị suy luận**.
- [ ] Biết số dòng N và số cụm/đơn vị độc lập G.
- [ ] Có phân phối kích thước cụm, không chỉ kích thước cụm trung bình.
- [ ] Đã xác định hoặc đánh giá cấu trúc phụ thuộc trong người, tài sản, vùng, thời gian hoặc mạng.
- [ ] Đã kiểm tra trùng ID, JOIN fanout, dữ liệu test/bot và dữ liệu đến muộn.
- [ ] Cửa sổ quan sát và điều kiện đủ tư cách nhất quán giữa nhóm và kỳ.
- [ ] Phân biệt kết quả 0 đã xác minh với kết quả bị thiếu/chưa biết.
- [ ] Không giả định N dòng bằng N thông tin độc lập khi có dữ liệu lặp.
- [ ] Nếu dùng design effect, ghi rõ **m, ICC, giả định và đại lượng** được hiệu chỉnh.
- [ ] Không coi cỡ mẫu hiệu dụng là số người dùng thực tế.
- [ ] Nếu cụm không đều, có trọng số hoặc đa cấp, dùng phương pháp phù hợp thiết kế.
- [ ] Nếu bootstrap, lấy lại **đúng đơn vị độc lập** và giữ cấu trúc cụm.
- [ ] Nếu KPI là tỷ lệ theo event, bootstrap tử số/mẫu số của cụm chứ không đổi sang KPI theo người.
- [ ] Nếu A/B được randomize theo user, không dùng event độc lập để tự làm tăng power.
- [ ] Nếu có spillover hoặc interference, xem lại thiết kế randomization chứ không chỉ sửa SE.
- [ ] Với dữ liệu trước–sau, cân nhắc phép phân tích theo cặp thay vì mặc định hai mẫu độc lập.
- [ ] Với chuỗi thời gian, kiểm tra tự tương quan, xu hướng, mùa vụ và điểm gãy.
- [ ] Với khảo sát, kiểm tra coverage, không phản hồi, tầng, cụm và trọng số.
- [ ] Không xem cỡ mẫu lớn là bằng chứng không còn thiên lệch.
- [ ] Báo ước lượng, SE/CI, n, G, phương pháp và giới hạn suy luận.
- [ ] Nếu có nhiều kiểm định hoặc kế hoạch thay đổi giữa chừng, ghi lại và phân biệt khám phá với kiểm định định trước.
- [ ] Khuyến nghị dựa trên **mức hiệu ứng, độ bất định, chi phí và ý nghĩa kinh doanh**, không chỉ p-value.
- [ ] Bảo đảm dữ liệu và đầu ra được sử dụng, lưu và chia sẻ đúng quyền.

**Ghi nhớ:** Cỡ mẫu lớn chỉ làm độ chính xác tăng như mong đợi khi các dữ liệu bổ sung thực sự mang **thông tin mới phù hợp mô hình và mục tiêu suy luận**. Khi nhiều sự kiện thuộc cùng người dùng, cùng tài sản hoặc cùng giai đoạn, hãy quan tâm **số cụm, mức tương quan và đại lượng đích**, không chỉ COUNT(*). Trong Data Analytics, hiểu cấu trúc phụ thuộc là điều kiện để tính sai số đúng, lập kế hoạch thử nghiệm khả thi và đưa ra khuyến nghị đáng tin.
