# Đánh giá tác động của dữ liệu lỗi đến chỉ số và kết luận

Một báo cáo ghi tỷ lệ xác nhận đơn thuê là **62,26%**, thấp hơn ngưỡng **64%** do bộ phận vận hành đặt ra. Nếu số liệu đúng, người quản lý có thể quyết định dành nguồn lực để cải tiến quy trình. Nhưng nếu dữ liệu chứa các yêu cầu bị nhân bản, sự kiện xác nhận bị thiếu hoặc nhóm mới tạo chưa đủ thời gian theo dõi, con số 62,26% có thể phản ánh **lỗi đo lường** nhiều hơn là chất lượng vận hành.

Trong **Data Analytics**, đánh giá chất lượng dữ liệu không dừng ở việc báo “có 3% dòng lỗi”. Điều cần xác định là **lỗi làm thay đổi tử số, mẫu số, độ đại diện, ước lượng thống kê và quyết định kinh doanh như thế nào**. Kết luận từ Python, R, kiểm định giả thuyết, thử nghiệm A/B, phân khúc hay dự báo chỉ đáng tin khi ảnh hưởng của lỗi dữ liệu được kiểm tra và báo cáo tương xứng.

Sau bài học, người học có thể:

- Liên kết từng loại lỗi với cơ chế sai lệch của KPI: đếm thừa, đếm thiếu, chọn mẫu, gán nhãn sai, sai thời gian và sai liên kết.
- Tính độ lệch **tuyệt đối**, **tương đối** và **theo điểm phần trăm** giữa KPI đo được với phương án kiểm chứng.
- Phân biệt lỗi **ngẫu nhiên**, **có hệ thống** và **khác nhau giữa các nhóm**; nhận diện khi nào kết luận có thể đảo chiều.
- Dùng đối chiếu nguồn, phân tích độ nhạy, khoảng giới hạn (*bounds*) và kiểm tra phân khúc để đánh giá rủi ro khi chưa biết giá trị thật.
- Đưa ra quyết định có căn cứ về việc **sửa dữ liệu, giới hạn cách sử dụng, thu thập bổ sung hoặc tạm hoãn kết luận**.

## 1. Từ lỗi dữ liệu đến hậu quả kinh doanh

Một lỗi chỉ trở thành rủi ro phân tích khi nó ảnh hưởng đến đại lượng cần đo hoặc quá trình suy luận. Các bước liên kết thường là:

**Lỗi nguồn → Sai quần thể hoặc giá trị → Sai chỉ số/ước lượng → Sai cách giải thích → Quyết định có nguy cơ không phù hợp.**

Ví dụ:

| Lỗi | Cơ chế ảnh hưởng | Hậu quả có thể xảy ra |
| --- | --- | --- |
| Một yêu cầu thuê xuất hiện nhiều dòng | Mẫu số hoặc tử số bị nhân lên không đồng đều | Tỷ lệ xác nhận lệch; tổng đơn lớn hơn thực tế |
| Sự kiện xác nhận thành công bị mất | Ghi nhận yêu cầu thành thất bại hoặc không xác định | Tỷ lệ thành công bị đánh giá thấp |
| Chỉ quan sát khách đã hoàn tất đơn | Loại nhóm thất bại khỏi mẫu số | Tỷ lệ hoàn tất bị thổi phồng |
| Thiếu log chủ yếu trên Android | Sai lệch tập trung ở một phân khúc | Android có vẻ kém hơn iOS dù khác biệt thật nhỏ hoặc ngược lại |
| Dùng thời gian nạp thay cho thời gian xảy ra | Sự kiện bị đưa sai kỳ hoặc sai cửa sổ kết quả | Chênh lệch theo ngày, tỷ lệ đúng hạn sai |
| Nối một đơn với nhiều dòng sự kiện rồi cộng tiền | Nhân bản giá trị đơn | Doanh thu, AOV hoặc chi phí bị phóng đại |
| Nhãn khách mới/quay lại bị cập nhật ngược về quá khứ | Gán sai đặc tính tại thời điểm phân tích | So sánh cohort hoặc mô hình dự báo bị lệch |
| Chỉ dùng các kỳ đã có dữ liệu đầy đủ khi huấn luyện, nhưng kỳ hiện tại chưa chốt | Chuỗi có độ trễ đo lường không đồng nhất | Mô hình dự báo nhận nhầm độ trễ thành nhu cầu giảm |

Cùng một tỷ lệ dòng lỗi có thể gây hậu quả rất khác nhau. **1% lỗi ở một trường không dùng trong phân tích** có thể ít ảnh hưởng hơn **0,5% lỗi nằm ở trạng thái thành công hoặc ở nhóm nhỏ quyết định một chính sách quan trọng**.

Vì vậy, cần đánh giá **mức độ ảnh hưởng tới câu hỏi kinh doanh**, không xếp hạng nguồn dữ liệu chỉ bằng một tỷ lệ lỗi tổng hợp.

## 2. Xác định đại lượng đích trước khi đo sai lệch

Trước khi kiểm tra tác động, phải nêu rõ **giá trị muốn đo** (*estimand* hoặc đại lượng mục tiêu) và **quy tắc tạo KPI**. Với một tỷ lệ chuyển đổi theo cohort:

\[
p = \frac{N}{D},
\]

trong đó:

- **D** là số đơn vị đủ điều kiện trong quần thể và cửa sổ thời gian đã thống nhất.
- **N** là số đơn vị thuộc mẫu số có kết quả thành công theo đúng điều kiện.
- **p** là tỷ lệ tính từ các đơn vị phù hợp, với D lớn hơn 0.

Ví dụ, tỷ lệ yêu cầu thuê được xác nhận trong 24 giờ:

- **Đơn vị:** Một request_id hợp lệ, duy nhất.
- **Mẫu số:** Yêu cầu hợp lệ được tạo trong kỳ và đã đủ 24 giờ quan sát, có chính sách xử lý dữ liệu đến muộn.
- **Tử số:** Các request_id trong mẫu số có xác nhận hợp lệ trong khoảng từ thời điểm tạo đến không quá 24 giờ sau khi tạo.
- **Thời gian:** Giữ nhất quán múi giờ, mốc tạo và thời điểm chốt dữ liệu.
- **Giá trị thiếu:** Phân biệt “không thấy xác nhận” với “biết chắc không xác nhận đúng hạn”.

Nếu chưa xác định đúng đơn vị và mẫu số, rất khó kết luận một bản ghi “lỗi” làm KPI tăng hay giảm. Chẳng hạn, **hai sự kiện xác nhận** cho cùng một yêu cầu có thể hoàn toàn hợp lệ trong log thao tác nhưng **không được đếm là hai yêu cầu thành công**.

### Phân biệt dữ liệu thật với nguồn đối chiếu

Trong thực tế, giá trị “đúng” đôi khi không quan sát được hoàn toàn. Có thể dùng:

- Nguồn nghiệp vụ đã được xác minh, như lịch sử trạng thái giao dịch.
- Một mẫu bản ghi được đối soát thủ công theo quy trình thống nhất.
- Log máy chủ độc lập hoặc bằng chứng đối chiếu có phạm vi rõ.
- Một khoảng giá trị khả dĩ khi kết quả còn thiếu và chưa biết đúng/sai.

**Nguồn đối chiếu cũng có thể chứa lỗi.** Hãy ghi xuất xứ, ngày chốt và giới hạn của bằng chứng, không gọi một nguồn là “chân lý tuyệt đối” nếu chưa được kiểm chứng.

## 3. Lượng hóa sai lệch của KPI

Giả sử chỉ số thật theo phép đối chiếu được coi là p, còn chỉ số từ dữ liệu đang dùng là \(\hat p\).

Các đại lượng cần phân biệt:

- **Độ lệch theo điểm phần trăm (pp):** \((\hat p-p)\times100\) nếu p là tỷ lệ từ 0 đến 1.
- **Độ lệch tuyệt đối:** \(|\hat p-p|\), hoặc nhân 100 để trình bày bằng điểm phần trăm.
- **Độ lệch tương đối:** \((\hat p-p)/p\times100\%\), chỉ xác định khi p khác 0.
- **Sai lệch theo phân khúc:** \(\hat p_g-p_g\) cho từng nhóm g; thường đáng quan tâm hơn sai lệch chung.

Ví dụ, tỷ lệ thật 65%, tỷ lệ báo cáo 62,26%:

- Sai lệch là **−2,74 điểm phần trăm** khi làm tròn đến hai chữ số.
- Sai lệch tương đối xấp xỉ **−4,21%** so với mức 65%.
- Đây **không phải** cùng ý nghĩa với “giảm 2,74%”.

### 3.1. Công thức lan truyền lỗi tử số và mẫu số

Giả sử giá trị đúng của tỷ lệ là \(N/D\). Sai lệch đo lường làm tử số thay đổi \(\Delta N\) và mẫu số thay đổi \(\Delta D\), với D và \(D+\Delta D\) đều khác 0. Khi đó:

\[
\hat p = \frac{N+\Delta N}{D+\Delta D},
\]

và sai lệch chính xác là:

\[
\hat p-p
= \frac{D\Delta N-N\Delta D}{D(D+\Delta D)}.
\]

Công thức cho thấy:

1. Đếm thừa tử số nhưng giữ mẫu số nguyên thường làm tỷ lệ tăng.
2. Đếm thừa mẫu số nhưng giữ tử số nguyên thường làm tỷ lệ giảm.
3. Nếu cả hai cùng thay đổi, dấu sai lệch **phụ thuộc vào tỷ trọng thành công của các bản ghi bị thêm hoặc mất**.
4. Có thể có nhiều lỗi tự triệt tiêu khiến KPI tổng gần đúng, nhưng các phân khúc, tổng số lượng hoặc phân tích sâu vẫn sai.

**Không được mặc định** rằng lỗi càng nhiều thì tỷ lệ càng thấp; hướng sai lệch phải được xác định theo cơ chế dữ liệu.

## 4. Ví dụ số học: lỗi kết hợp có thể đảo quyết định

*Toàn bộ số liệu trong bài là giả định học tập, không phải dữ liệu thực của doanh nghiệp.*

Một nền tảng cho thuê có **1.000 yêu cầu hợp lệ, duy nhất**, đã đủ 24 giờ theo dõi. Nguồn kiểm chứng độc lập xác định **650 yêu cầu** được xác nhận đúng hạn.

Tỷ lệ theo nguồn kiểm chứng:

\[
p = \frac{650}{1.000}\times100\% = 65,00\%.
\]

Trong bảng đầu vào của báo cáo, hai loại lỗi xuất hiện:

- **Nhân bản 60 dòng yêu cầu**, gồm 40 dòng của những yêu cầu đã thành công và 20 dòng của những yêu cầu không thành công. Các dòng nhân bản không phải yêu cầu mới.
- **Thiếu bằng chứng xác nhận của 30 yêu cầu thành công khác**, khiến chúng bị gán nhầm thành “không xác nhận”. Để tính minh họa, giả định 30 yêu cầu này không nằm trong 40 dòng thành công bị nhân bản.

Nếu truy vấn đếm thẳng số dòng và xem thiếu xác nhận là thất bại:

| Đại lượng | Dữ liệu được kiểm chứng | Dữ liệu lỗi |
| --- | ---: | ---: |
| Mẫu số | 1.000 yêu cầu duy nhất | 1.000 + 60 = **1.060 dòng** |
| Tử số | 650 yêu cầu thành công | 650 + 40 − 30 = **660 dòng thành công** |
| Tỷ lệ | **65,00%** | **660 / 1.060 ≈ 62,26%** |

Sai lệch của tỷ lệ báo cáo so với tỷ lệ kiểm chứng:

\[
62,26415\%-65,00\% \approx -2,73585\text{ điểm phần trăm}.
\]

Có thể đối chiếu với công thức phần trước khi lấy \(\Delta N = +10\), \(\Delta D = +60\):

\[
\hat p-p
=\frac{1.000(10)-650(60)}{1.000(1.060)}
=\frac{-29.000}{1.060.000}
\approx-0,02736.
\]

Giả sử người quản lý đặt điều kiện **nếu tỷ lệ thấp hơn 64%, ưu tiên điều tra khẩn cấp**. Theo báo cáo lỗi (62,26%), điều kiện được kích hoạt; theo số liệu kiểm chứng (65%), điều kiện này không được kích hoạt.

**Rủi ro quyết định:** Cùng một hoạt động vận hành có thể bị xếp vào hai trạng thái khác nhau chỉ vì chất lượng đo lường. Đó là lý do đánh giá tác động phải đi đến câu hỏi **“Kết luận hoặc hành động có thay đổi không?”**, chứ không chỉ dừng ở số dòng nhân bản hay thiếu.

### 4.1. Không sửa bằng cách xóa dòng tùy ý

Một thao tác bỏ bản ghi trùng theo request_id có thể xử lý phần nhân bản nếu xác nhận các dòng thực sự đại diện cùng một yêu cầu. Nhưng nếu hai bản ghi cùng ID chứa thời gian hoặc trạng thái xung đột, việc giữ “dòng đầu tiên” hoặc “dòng cuối cùng” tùy ý có thể tạo lỗi mới.

Cần xác định:

- Khóa nghiệp vụ nào là duy nhất ở grain của KPI?
- Hai dòng trùng vì gửi lại sự kiện, lỗi nhập, bản lưu lịch sử hay thực sự là các giao dịch khác nhau?
- Nguồn nào có lịch sử trạng thái đáng tin để khôi phục kết quả đúng?
- Bản ghi đã được sửa vào lúc nào và ở thời điểm chốt dữ liệu có thể biết thông tin đó chưa?
- Sau khi sửa, KPI có đối chiếu lại được theo từng ngày và nhóm không?

Trong ví dụ, **loại dòng trùng không tự khôi phục 30 xác nhận bị thiếu**. Nếu chỉ xử lý một loại lỗi, kết quả có thể vẫn sai và không nên báo đã “sạch hoàn toàn”.

## 5. Thiếu dữ liệu: sai lệch đến từ cơ chế thiếu

Không phải mọi dữ liệu thiếu đều giống nhau. Một timestamp xác nhận rỗng có thể có nghĩa yêu cầu chưa xác nhận, hệ thống chưa nạp log hoặc một sự kiện đã mất. Nếu gộp tất cả thành “thất bại”, tỷ lệ thành công thường bị đánh giá thấp.

Ba cơ chế thiếu thường được thảo luận:

| Cơ chế | Ý nghĩa | Ví dụ giả định | Hàm ý |
| --- | --- | --- | --- |
| **MCAR – Missing Completely At Random** | Xác suất thiếu không phụ thuộc vào biến quan sát và biến còn thiếu, trong mô hình xem xét | Một lỗi ghi ngẫu nhiên làm mất bản ghi không liên quan kết quả hay nhóm | Phân tích bản ghi đầy đủ có thể không bị thiên lệch theo một số mục tiêu, nhưng thường giảm độ chính xác. |
| **MAR – Missing At Random** | Sau khi điều kiện hóa trên các biến đã quan sát, tính thiếu không còn phụ thuộc vào giá trị bị thiếu | Log thiếu chủ yếu ở phiên bản ứng dụng cũ, và phiên bản app đã được ghi nhận | Có thể áp dụng phương pháp điều chỉnh phù hợp nếu các giả định và mô hình đáp ứng. |
| **MNAR – Missing Not At Random** | Khả năng thiếu vẫn phụ thuộc vào giá trị chưa quan sát ngay cả sau khi xét biến quan sát | Những người gặp thất bại đặc biệt dễ mất log, ngay cả khi đã xét thiết bị và phiên bản | Không thể khắc phục chắc chắn chỉ bằng dữ liệu đã có; cần phân tích độ nhạy hoặc thu thập bổ sung. |

Không nên gắn nhãn MCAR, MAR hoặc MNAR chỉ bằng trực giác. Có thể kiểm tra tính thiếu theo thiết bị, kỳ, trạng thái, loại giao dịch và dữ liệu đối chiếu; song **chứng minh MAR/MNAR bằng dữ liệu quan sát thường không khả thi nếu không có giả định hoặc nguồn bổ sung**.

### 5.1. Bỏ bản ghi thiếu có thể làm sai quần thể

Nếu loại khỏi bảng những khách không có nhãn CRM, ta không chỉ làm mất thông tin phân khúc mà còn có thể loại các khách ít hoạt động hoặc vừa đăng ký. Khi đó, mẫu còn lại không đại diện cho quần thể đang cần ra quyết định.

Cách xử lý phải phụ thuộc mục tiêu:

- Nếu thiếu **trường phân khúc** nhưng KPI chính vẫn tính được, có thể giữ nhóm “không rõ phân khúc” và báo độ bao phủ.
- Nếu thiếu **kết quả thành công** của một đơn vị đủ điều kiện, phải xử lý là kết quả không biết, điều tra nguồn hoặc tính khoảng giá trị khả dĩ.
- Nếu thiếu **khóa đơn vị**, chưa thể tin phép đếm duy nhất; cần đối chiếu ID hoặc nêu phần không kiểm chứng được.
- Nếu thiếu **thời điểm sự kiện**, có thể biết giao dịch thành công nhưng chưa biết thành công trong 24 giờ hay không; phải tách hai khái niệm.

### 5.2. Khi nào dùng tỷ lệ bản ghi đầy đủ?

Phép tính chỉ trên các bản ghi có kết quả quan sát được (*complete-case*) có thể hữu ích để đối chiếu, nhưng là tỷ lệ của **nhóm được quan sát**, không mặc nhiên là tỷ lệ của toàn bộ cohort. Muốn suy rộng phải kiểm tra điều kiện đại diện hoặc sử dụng mô hình có giả định phù hợp.

Việc điền giá trị thiếu bằng trung bình, số 0 hay trạng thái phổ biến không phải biện pháp trung tính: nó thêm giả định và có thể làm giảm phương sai, thay đổi mối liên hệ giữa các biến hoặc khiến khoảng tin cậy quá hẹp.

## 6. Tính khoảng giới hạn khi chưa biết kết quả thật

Có những trường hợp chưa thể khôi phục kết quả từng bản ghi. Khi đó, một **khoảng giới hạn** đơn giản thường hữu ích hơn việc chọn bừa một tỷ lệ điểm.

Giả sử có **1.000 yêu cầu hợp lệ** trong cohort đã đủ thời gian theo dõi:

- **600** yêu cầu có bằng chứng xác nhận đúng hạn.
- **320** yêu cầu có bằng chứng không xác nhận đúng hạn.
- **80** yêu cầu có trạng thái kết quả **chưa xác minh được** vì thiếu dữ liệu.

Nếu 80 kết quả thiếu có thể là thành công hoặc thất bại, mà không có thêm giả định, tỷ lệ thật của cohort nằm trong:

\[
p_{\min}=\frac{600}{1.000}=60\%,\qquad
p_{\max}=\frac{600+80}{1.000}=68\%.
\]

Trong khi đó, chỉ tính những bản ghi đã biết kết quả cho ra:

\[
p_{\text{known}}=\frac{600}{600+320}=\frac{600}{920}\approx65,22\%.
\]

**65,22% không đương nhiên là ước lượng không thiên lệch** cho toàn cohort; nó là kết quả của nhóm 920 yêu cầu có trạng thái đã xác minh.

Nếu ngưỡng quyết định là **65%**, khoảng [60%, 68%] nằm cả hai phía ngưỡng. Không thể xác nhận từ dữ liệu này rằng KPI đã đạt hay chưa đạt ngưỡng. Người phân tích nên đề xuất đối chiếu thêm 80 trường hợp, phân tích độ nhạy về cơ chế thiếu hoặc một quyết định có điều kiện.

### 6.1. Phân tích các kịch bản hợp lý

Nếu có bằng chứng từ mẫu kiểm tra hoặc nguồn độc lập, có thể xây kịch bản rõ giả định:

| Giả định về 80 yêu cầu chưa xác minh | Số thành công giả định trong nhóm thiếu | Tỷ lệ trên 1.000 yêu cầu |
| --- | ---: | ---: |
| Không yêu cầu nào thành công | 0 | 60,0% |
| 25% thành công | 20 | 62,0% |
| 50% thành công | 40 | 64,0% |
| 75% thành công | 60 | 66,0% |
| Tất cả thành công | 80 | 68,0% |

Đây là **phân tích độ nhạy** chứ không phải các ước lượng độc lập từ dữ liệu. Những tỷ lệ thành công giả định cần được ghi rõ; chọn kịch bản 50% vì thấy hợp lý chưa biến nó thành sự thật.

Nếu một quyết định không thay đổi ở toàn bộ kịch bản khả dĩ, kết luận có độ vững tốt hơn đối với riêng nguồn bất định đã khảo sát. Ngược lại, nếu quyết định thay đổi ở các kịch bản hợp lý, rủi ro dữ liệu cần được ưu tiên xử lý trước khi triển khai.

## 7. Lỗi khác nhau giữa các nhóm nguy hiểm hơn mức lỗi chung

Một tỷ lệ lỗi tổng thể thấp có thể che giấu sai lệch rất lớn ở một nhóm nhỏ hoặc giữa hai nhánh thử nghiệm.

### 7.1. Phân khúc thiết bị

Giả sử có hai nhóm yêu cầu thuê:

| Nhóm | Mẫu số thực | Xác nhận thực | Tỷ lệ thực |
| --- | ---: | ---: | ---: |
| Di động | 600 | 360 | 60,0% |
| Máy tính | 400 | 290 | 72,5% |
| **Tổng** | **1.000** | **650** | **65,0%** |

Nếu **30 sự kiện xác nhận chỉ bị thiếu trên di động**, báo cáo đo được:

| Nhóm | Thành công quan sát | Mẫu số | Tỷ lệ quan sát |
| --- | ---: | ---: | ---: |
| Di động | 330 | 600 | 55,0% |
| Máy tính | 290 | 400 | 72,5% |
| **Tổng** | **620** | **1.000** | **62,0%** |

Tỷ lệ chung bị giảm **3 điểm phần trăm**, nhưng tỷ lệ di động bị giảm **5 điểm phần trăm**, khiến chênh lệch máy tính–di động tăng từ **12,5** lên **17,5 điểm phần trăm**.

Nếu không kiểm tra thiếu sự kiện theo phân khúc, nhóm có thể ưu tiên sửa giao diện di động chỉ vì hệ thống ghi nhận trên di động kém tin cậy.

### 7.2. Trong A/B test, lỗi đo lường có thể đảo dấu hiệu ứng

Một thử nghiệm giả định có hai nhóm được phân ngẫu nhiên:

| Nhóm | Yêu cầu đủ điều kiện | Xác nhận thực | Tỷ lệ thực | Xác nhận bị mất log |
| --- | ---: | ---: | ---: | ---: |
| Đối chứng | 1.000 | 650 | 65,0% | 10 |
| Thử nghiệm | 1.000 | 680 | 68,0% | 60 |

Hiệu ứng theo dữ liệu kiểm chứng là **68% − 65% = +3 điểm phần trăm**.

Nếu tính từ log thiếu và xem sự kiện không xuất hiện là thất bại:

- Đối chứng: (650 − 10) / 1.000 = **64,0%**.
- Thử nghiệm: (680 − 60) / 1.000 = **62,0%**.
- Chênh lệch quan sát: **−2 điểm phần trăm**.

Lỗi ghi nhận khác nhau giữa hai nhánh làm **đảo dấu hiệu ứng**, dù việc phân nhóm người dùng ban đầu có thể hoàn toàn hợp lệ. Một phép kiểm định p-value trên chỉ số bị đo sai không khắc phục được thiên lệch này.

Cần kiểm tra:

- Mức độ thiếu, đếm lặp, tính hợp lệ của sự kiện **theo từng nhánh thử nghiệm**.
- Tỷ lệ được phân nhóm, số đơn vị đủ điều kiện, các trường hợp loại trừ sau phân nhóm.
- Sự khác biệt phiên bản SDK, môi trường, khả năng gửi log và thời gian quan sát.
- Tính tương thích của nguồn nghiệp vụ đối chiếu với hai nhóm.
- Việc thay đổi pipeline đo lường có xảy ra cùng lúc với triển khai tính năng hay không.

Nếu không có dữ liệu kiểm chứng, những con số “thực” trong ví dụ chỉ dùng để minh họa cơ chế rủi ro; không được trình bày như giá trị mà nhóm phân tích thực tế có thể biết chắc.

## 8. Dữ liệu sai thời gian làm méo cohort, retention và dự báo

Dữ liệu thời gian không chỉ là một cột hỗ trợ. Nó xác định **ai nằm trong mẫu số, kết quả có đúng hạn và kỳ nào được so sánh**.

| Lỗi thời gian | Tác động có thể xảy ra |
| --- | --- |
| Múi giờ không thống nhất | Sự kiện cuối ngày rơi vào kỳ khác; thay đổi cohort và phân khúc theo ngày |
| Dùng ingestion_time thay cho event_time | Tính sai thời gian phản hồi, nhất là khi log gửi muộn |
| Trộn timestamp tính bằng giây và mili giây | Thời gian sai nhiều bậc độ lớn; cửa sổ đo vô nghĩa |
| Ngày lịch và 24 giờ được coi là giống nhau | KPI D1/D7 hoặc tỷ lệ đúng hạn không cùng định nghĩa |
| Cohort mới chưa đủ thời gian theo dõi | Tỷ lệ chuyển đổi/retention kỳ gần hiện tại thường bị đánh giá thấp |
| Chỉ lưu trạng thái hiện tại, không có lịch sử | Không biết kết quả từng xảy ra khi nào |
| Bổ sung dữ liệu hoặc điều chỉnh vào kỳ cũ | Báo cáo cùng một kỳ thay đổi sau khi công bố |

### 8.1. Ví dụ về cohort chưa trưởng thành

Một cohort có 500 người đăng ký hôm qua, trong đó chỉ 200 người đã có đủ 24 giờ quan sát tại lúc trích xuất. Nếu 120 người trong nhóm đủ 24 giờ hoàn thành onboarding, ta có thể báo **120 / 200 = 60% trong nhóm đã đủ thời gian**.

Không được báo **120 / 500 = 24% là tỷ lệ hoàn thành cuối cùng trong 24 giờ** của cả cohort, vì 300 người còn lại chưa hết thời gian có cơ hội hoàn thành. Đồng thời, nhóm đã trưởng thành có thể được tạo vào các giờ khác với nhóm chưa trưởng thành, nên **60% cũng chưa chắc đại diện cho cohort đầy đủ**.

Cách xử lý là chờ cohort đủ chín và kiểm tra độ trễ dữ liệu, dùng cohort lịch sử đã hoàn chỉnh, hoặc mô hình hóa quan sát bị kiểm duyệt với giả định và phương pháp phù hợp.

### 8.2. Theo dõi độ trễ nạp

Với event_time và received_at đáng tin cậy, có thể lập phân bố độ trễ nạp theo ngày, thiết bị hoặc nguồn. Chỉ số p95 độ trễ nạp **không bảo đảm 100% sự kiện đã đến**; còn phần đuôi muộn hoặc mất hẳn cần được xem xét khi chọn thời điểm chốt.

Trong chuỗi thời gian, thay đổi độ trễ dữ liệu giữa các kỳ có thể tạo một điểm gãy giả. Nếu mô hình dự báo học từ các kỳ đã được cập nhật đầy đủ nhưng dự báo hoặc giám sát từ các kỳ chưa hoàn chỉnh, độ chính xác đo được có thể không phản ánh hoạt động thực tế.

## 9. Gán nhãn sai và lỗi liên kết làm sai kết luận phân khúc

### 9.1. Gán nhãn sai (misclassification)

Ví dụ, một số yêu cầu bị đánh dấu “khách mới” vì bản ghi CRM chưa đồng bộ, dù khách đã giao dịch trước đó. Tỷ lệ theo nhóm khách mới bị pha trộn với khách cũ và có thể dẫn tới sai thứ tự ưu tiên.

Cần xác minh nhãn theo dữ liệu nghiệp vụ tại **thời điểm cần phân tích**, không tự động dùng trạng thái CRM cập nhật sau kết quả. Có thể kiểm tra một mẫu đối chiếu và lập ma trận nhầm lẫn để biết nhóm nào dễ bị gán sai hơn.

Nếu độ nhạy và độ đặc hiệu của một nhãn không đủ cao, các ước lượng theo nhóm cần được báo kèm giới hạn. Không nên sửa nhãn bằng một mô hình dự đoán rồi gọi mọi nhãn mới là giá trị thật, nhất là khi mô hình được huấn luyện từ chính dữ liệu có thiên lệch.

### 9.2. Join fanout

Giả sử một đơn thuê có giá trị 500.000 đồng, đi kèm ba sự kiện thao tác. Nếu nối bảng đơn (một dòng mỗi đơn) với bảng sự kiện (ba dòng mỗi đơn) rồi cộng giá trị đơn, tổng được báo thành **1.500.000 đồng** thay vì 500.000 đồng.

Lỗi nằm ở **grain** của bảng sau join, không nhất thiết ở dữ liệu nguồn. Cách đúng là xác định đơn vị phân tích, tổng hợp sự kiện về một dòng mỗi đơn trước khi nối nếu chỉ cần biến đặc trưng, và đối chiếu số đơn/tổng tiền trước–sau join.

### 9.3. Thiếu định danh khác với không có hành vi

Nếu không tìm thấy event “payment_clicked” cho một đơn, có nhiều khả năng: khách không nhấn nút, tracking mất, ID không khớp, luồng thanh toán khác hoặc sự kiện đến muộn. Gán tất cả trường hợp không khớp thành “khách không nhấn” là một lỗi đo lường, không phải phát hiện hành vi.

Điều này đặc biệt quan trọng khi dùng dữ liệu sự kiện để suy luận động cơ người dùng hoặc ưu tiên thay đổi giao diện.

## 10. Lỗi dữ liệu ảnh hưởng đến thống kê và mô hình như thế nào?

Tác động không giới hạn ở KPI đơn giản.

| Hoạt động phân tích | Rủi ro từ dữ liệu lỗi | Điều cần kiểm tra |
| --- | --- | --- |
| **Thống kê mô tả** | Tổng, tỷ lệ, trung vị, phân phối bị lệch | Grain, thiếu/trùng, giá trị bất hợp lý, độ bao phủ |
| **Phân khúc** | Thành viên bị gán sai nhóm; nhóm thiếu không đại diện | Nhãn theo thời điểm, độ chính xác nhãn, lỗi theo phân khúc |
| **Kiểm định giả thuyết** | Ước lượng lệch, phương sai/sai số chuẩn không phù hợp | Giả định quan sát độc lập, chọn mẫu, độ trễ và độ nhạy |
| **A/B test** | Sai lệch khác nhau giữa hai nhóm; loại trừ sau phân nhóm | Đối chiếu theo nhánh, mẫu phân nhóm gốc, chất lượng tracking |
| **Hồi quy và dự báo** | Sai biến đầu vào/nhãn, rò rỉ dữ liệu tương lai, điểm gãy chuỗi | Mốc thời gian có sẵn, sơ đồ dữ liệu, đánh giá ngoài mẫu |
| **Phân tích nguyên nhân** | Tương quan giả do thu thập dữ liệu hoặc chọn mẫu | Nguồn đối chiếu, yếu tố gây nhiễu, thiết kế nhận diện tác động |

### 10.1. Sai lệch và độ bất định là hai vấn đề khác nhau

- **Sai lệch có hệ thống (bias)** khiến ước lượng trung bình lệch khỏi đại lượng mục tiêu.
- **Độ biến động (variance)** phản ánh sự dao động do lấy mẫu hoặc nguồn ngẫu nhiên khác.
- **Sai số chuẩn** và **khoảng tin cậy** mô tả độ bất định theo giả định của mô hình và dữ liệu.

Một khoảng tin cậy rất hẹp quanh **một KPI bị đếm sai** vẫn không tạo ra kết luận đúng. Mẫu lớn có thể làm sai số lấy mẫu nhỏ, nhưng không tự sửa được tracking thiếu có hệ thống.

### 10.2. Một ngoại lệ “ít bản ghi” vẫn có thể quyết định kết luận

Nếu mục tiêu là phát hiện nhóm giao dịch giá trị cao, chỉ một lỗi đơn vị tiền tệ hoặc giao dịch bị nhân đôi có thể ảnh hưởng mạnh đến tổng tiền, trung bình hoặc phân bố đuôi. Với tỷ lệ hiếm như gian lận hay khiếu nại nghiêm trọng, một lượng nhỏ nhãn sai có thể chiếm tỷ trọng lớn của toàn bộ ca dương tính.

Vì thế nên đánh giá lỗi **theo độ nhạy của chỉ số**: chỉ số tổng, trung bình, trung vị, percentile, tỷ lệ hiếm, chênh lệch giữa nhóm và đầu ra mô hình có mức nhạy khác nhau.

## 11. Quy trình đánh giá tác động theo sáu bước

### Bước 1 — Khóa định nghĩa chỉ số và quyết định cần hỗ trợ

Ghi rõ KPI, tử số, mẫu số, cửa sổ thời gian, nhóm đủ điều kiện, nguồn chuẩn, phân khúc và ngưỡng quyết định. Nếu định nghĩa thay đổi trong khi kiểm tra, cần lưu phiên bản để không so sánh hai đại lượng khác nhau.

### Bước 2 — Lập danh sách lỗi và đường lan truyền

Phân loại theo **đầy đủ**, **duy nhất**, **hợp lệ**, **nhất quán**, **kịp thời**, **độ chính xác** và **độ bao phủ**. Với mỗi lỗi, ghi trường bị ảnh hưởng, số bản ghi, nhóm tập trung và phần công thức có thể bị tác động.

Không đánh đồng 100 sự kiện lặp với 100 người dùng bị đếm lặp: cần kiểm tra grain và cách truy vấn sử dụng dữ liệu.

### Bước 3 — Xây dựng nguồn hoặc mẫu đối chiếu có xuất xứ

Ưu tiên đối soát có cơ sở nghiệp vụ: trạng thái xác nhận từ hệ thống gốc, lịch sử thay đổi, bản ghi thanh toán hoặc một mẫu kiểm tra bằng quy trình độc lập. Nếu lấy mẫu thủ công, ghi cách chọn mẫu và quy mô, tránh chỉ kiểm tra những trường hợp dễ tiếp cận.

### Bước 4 — Tính KPI theo các phương án nhất quán

Ít nhất so sánh:

1. **KPI hiện hành:** Cách dashboard hoặc truy vấn đang tính.
2. **KPI sau sửa lỗi có thể xác minh:** Loại đếm lặp đúng nghĩa, phục hồi trạng thái hoặc timestamp khi có bằng chứng.
3. **KPI trong kịch bản thiếu:** Giới hạn thấp/cao hoặc kịch bản độ nhạy.
4. **KPI theo phân khúc và thời gian:** Nơi lỗi tập trung hoặc gây thay đổi thứ tự ưu tiên.

Việc “sửa” phải có quy tắc, người chịu trách nhiệm và khả năng tái lập. Không chọn cách sửa chỉ vì nó đưa KPI gần mục tiêu mong muốn.

### Bước 5 — Đánh giá tính vững của kết luận

Hỏi cụ thể:

- Dấu và độ lớn chênh lệch còn giữ khi thay giả định xử lý lỗi không?
- Thứ tự ưu tiên giữa các nhóm có thay đổi không?
- Khoảng khả dĩ của KPI có nằm cả hai phía ngưỡng ra quyết định không?
- Kết quả A/B hoặc hồi quy có phụ thuộc mạnh vào một nguồn/nhóm bị lỗi không?
- Nếu chưa thể sửa, quyết định nào vẫn an toàn trong mọi kịch bản được xem là hợp lý?

Có thể nêu điều kiện “kết luận ổn định trong các kịch bản đã kiểm tra”, nhưng không được biến nó thành “kết luận chắc chắn đúng” khi các loại lỗi khác chưa đánh giá.

### Bước 6 — Lập quyết định xử lý và theo dõi phòng ngừa

Với mỗi lỗi quan trọng, ghi: **ảnh hưởng đến KPI/kết luận**, hành động sửa hoặc hạn chế sử dụng, người phụ trách, hạn xử lý, cách kiểm tra lại và điều kiện cho phép phát hành báo cáo.

Nếu có sửa lịch sử, đánh dấu kỳ bị ảnh hưởng, phiên bản số liệu trước/sau và thông báo người đã sử dụng bản cũ khi phù hợp. Cần điều tra nguyên nhân trong pipeline để tránh cùng lỗi tái phát.

## 12. Mã Python minh họa: so sánh tỷ lệ và giới hạn dữ liệu thiếu

Đoạn mã sau dùng **pandas** trên một bảng nhỏ hoàn toàn giả định. Nó minh họa việc **không xóa trùng một cách mù quáng**, kiểm tra xung đột giữa bản ghi có cùng khóa và tính giới hạn khi có kết quả chưa xác minh.

~~~python
import pandas as pd

# confirmed_24h: True = xác nhận đúng hạn,
# False = biết chắc không xác nhận đúng hạn,
# None = chưa xác minh được kết quả.
raw = pd.DataFrame(
    [
        {"request_id": "A", "confirmed_24h": True},
        {"request_id": "A", "confirmed_24h": True},  # Bản ghi lặp
        {"request_id": "B", "confirmed_24h": False},
        {"request_id": "C", "confirmed_24h": None},
        {"request_id": "D", "confirmed_24h": True},
    ]
)
raw["confirmed_24h"] = raw["confirmed_24h"].astype("boolean")

assert raw["request_id"].notna().all()

# Phát hiện ID trùng và bản ghi xung đột.
duplicate_rows = int(raw["request_id"].duplicated(keep=False).sum())
distinct_ids = int(raw["request_id"].nunique())
conflicts = (
    raw.groupby("request_id")["confirmed_24h"]
    .nunique(dropna=True)
    .gt(1)
)

# Nếu có hai trạng thái đã biết trái ngược, không chọn đại một dòng.
if conflicts.any():
    raise ValueError("Cần đối chiếu nguồn để xử lý ID xung đột")

# Trong ví dụ, các dòng A hoàn toàn giống nhau về kết quả.
base = raw.drop_duplicates(subset="request_id").copy()

known_success = int(base["confirmed_24h"].eq(True).sum())
unknown = int(base["confirmed_24h"].isna().sum())
denominator = len(base)

lower_bound = known_success / denominator
upper_bound = (known_success + unknown) / denominator

# Chỉ dùng cho đối chiếu, KHÔNG coi giá trị thiếu = thất bại.
naive_rate = raw["confirmed_24h"].fillna(False).mean()

print({
    "raw_rows": len(raw),
    "distinct_requests": distinct_ids,
    "rows_with_duplicate_id": duplicate_rows,
    "confirmed_known": known_success,
    "unknown_outcome": unknown,
    "naive_rate": float(naive_rate),
    "lower_bound": lower_bound,
    "upper_bound": upper_bound,
})
~~~

Với các dòng minh họa:

- **raw_rows = 5**, **distinct_requests = 4**, có **2 dòng thuộc nhóm ID bị lặp** (đều là A).
- **confirmed_known = 2** (A và D), **unknown_outcome = 1** (C).
- Cách tính thiếu an toàn, coi C là thất bại và đếm thẳng năm dòng, cho **naive_rate = 3/5 = 60%**.
- Sau khi nhận đúng bốn đơn vị và giữ C ở trạng thái chưa biết, tỷ lệ thật của bốn yêu cầu nằm trong khoảng **2/4 = 50%** đến **3/4 = 75%**.

Khoảng rộng phản ánh thông tin chưa đầy đủ chứ không phải mô hình tính sai. Trong thực tế, cần thêm thời điểm tạo, thời điểm xác nhận, điều kiện đủ tư cách, độ trưởng thành và nguồn chuẩn; mã trên chỉ dạy cơ chế kiểm soát đếm trùng và kết quả thiếu.

**Không chạy một lệnh drop_duplicates rồi mặc nhiên cho rằng mọi dòng còn lại là chính xác.** Trường hợp cùng ID có giá trị mâu thuẫn, bản ghi đổi trạng thái theo thời gian hoặc sự kiện giao dịch bị hoàn tác cần một quy tắc xử lý dựa trên nghiệp vụ.

## 13. Ưu tiên sửa lỗi dựa trên tác động, không chỉ dựa trên số lượng

Một bảng phân loại tác động có thể giúp người ra quyết định tập trung vào vấn đề quan trọng:

| Đặc điểm | Mức cần quan tâm | Ví dụ |
| --- | --- | --- |
| Lỗi không ảnh hưởng đến trường dùng và không thay đổi quần thể | Thường ít tác động trực tiếp đến KPI đang xét | Thiếu một trường mô tả không được sử dụng |
| Lỗi làm KPI thay đổi nhưng không đổi lựa chọn trong các kịch bản có căn cứ | Vẫn cần khắc phục và ghi giới hạn | Tỷ lệ thay đổi từ 65,0% thành 64,8%, trong khi ngưỡng quyết định là 60% |
| Lỗi làm khoảng kết quả vượt qua ngưỡng quyết định | Ưu tiên cao; chưa thể chốt dựa riêng vào KPI | Khoảng KPI từ 60% đến 68%, ngưỡng 65% |
| Lỗi đảo dấu hoặc làm thay đổi thứ tự nhóm/thử nghiệm | Rủi ro cao với khuyến nghị hành động | Hiệu ứng A/B từ +3 pp thành −2 pp |
| Lỗi ảnh hưởng tính hợp lệ của nguồn hoặc tiết lộ dữ liệu ngoài quyền | Phải xử lý theo quy trình chuyên trách | Sai nguồn gốc, vi phạm điều kiện sử dụng hoặc lộ dữ liệu cá nhân |

Mức ưu tiên thực tế còn phụ thuộc **mức độ đảo ngược được của quyết định**, chi phí sai lầm, quy mô người dùng bị tác động và khả năng thu thập bằng chứng mới.

Không nên xây một điểm “chất lượng tổng” duy nhất rồi bỏ qua chi tiết. Ví dụ, tỷ lệ thiếu thấp có thể tạo cảm giác an toàn dù tất cả lỗi rơi vào nhánh thử nghiệm cần đánh giá. Hãy luôn báo **tác động tới KPI và quyết định cụ thể**.

### Ví dụ ma trận quyết định sau kiểm tra

| Trạng thái bằng chứng | Hướng xử lý phù hợp |
| --- | --- |
| KPI nhất quán giữa nguồn, các lỗi không ảnh hưởng đến ngưỡng và kết luận vẫn ổn định | Có thể phát hành với mô tả phạm vi và giới hạn đã kiểm tra |
| Có cách sửa được xác minh, KPI sau sửa khác đáng kể so với số liệu công bố | Tính lại, lưu phiên bản, thông báo điều chỉnh và rà soát quyết định đã dùng số cũ |
| Không xác minh hết được nhưng khoảng độ nhạy không vượt ngưỡng quyết định | Có thể cân nhắc quyết định có điều kiện, nêu rõ các giả định và rủi ro còn lại |
| Khoảng kết quả hoặc thứ tự nhóm thay đổi dưới kịch bản hợp lý | Chưa chốt kết luận đơn trị; thu thập bổ sung hoặc giới hạn hành động |
| Nguồn không đáng tin cho mục tiêu, không có phép đo thay thế | Điều chỉnh mục tiêu phân tích hoặc tạm dừng phát hành KPI đó |

## 14. Mẫu báo cáo tác động chất lượng dữ liệu

Một báo cáo ngắn nên gắn chặt **lỗi → đại lượng bị ảnh hưởng → giới hạn kết luận → hành động**. Có thể dùng mẫu:

| Trường | Nội dung cần ghi |
| --- | --- |
| Quyết định kinh doanh | Người quyết định, các phương án, ngưỡng và thời hạn |
| KPI và phiên bản định nghĩa | Công thức, grain, tử số, mẫu số, cửa sổ, quần thể đủ điều kiện |
| Kỳ dữ liệu và thời điểm chốt | Kỳ cohort, mốc dữ liệu, độ trễ, phần chưa trưởng thành |
| Lỗi phát hiện | Loại lỗi, nguồn, số dòng/đơn vị, phạm vi thời gian và nhóm bị ảnh hưởng |
| Cơ chế ảnh hưởng | Lỗi làm tăng/giảm tử số, mẫu số, gán nhãn, điều kiện chọn mẫu hoặc liên kết như thế nào |
| Bằng chứng kiểm chứng | Nguồn đối chiếu, mẫu kiểm tra, quy tắc phục hồi và giới hạn |
| KPI hiện hành | Giá trị trước sửa với đơn vị và số quan sát |
| KPI sau đối chiếu | Giá trị sau sửa nếu xác minh được; nêu ngày và phiên bản |
| Phân tích độ nhạy | Khoảng dưới/trên hoặc kịch bản có giả định rõ |
| Kết luận theo nhóm | Lỗi có tập trung theo phân khúc, kỳ, nhánh thử nghiệm không |
| Tác động đến quyết định | Có thay ngưỡng, thứ tự ưu tiên, dấu hiệu ứng hoặc khuyến nghị không |
| Hành động và trách nhiệm | Sửa pipeline, đối soát, hạn dùng báo cáo, chủ sở hữu, ngày xác nhận |
| Điều kiện phát hành | Tiêu chí tối thiểu trước khi sử dụng số liệu cho quyết định |

Một phát biểu tốt, có thể được người quản lý sử dụng:

> “Tỷ lệ xác nhận đang báo là 62,26%. Sau khi đối soát các yêu cầu trùng và sự kiện xác nhận thiếu, tỷ lệ của cùng cohort là 65,00% theo nguồn kiểm chứng. Vì ngưỡng hành động là 64%, không nên sử dụng bản 62,26% để kích hoạt quyết định như trước; cần cập nhật báo cáo và kiểm tra ảnh hưởng tới các phân khúc.”

Nếu chưa có nguồn kiểm chứng đủ tin cậy, nên báo:

> “KPI hiện chưa xác minh được chính xác. Theo các giả định đã nêu, tỷ lệ nằm trong khoảng 60%–68%, cắt qua ngưỡng 65%. Chưa đủ cơ sở để kết luận KPI đạt ngưỡng; đề xuất đối soát 80 yêu cầu chưa rõ trạng thái.”

## 15. Bài tập thực hành

*Tình huống dưới đây độc lập với các ví dụ trước; không cộng dồn số liệu.*

Một ứng dụng muốn quyết định có mở rộng tính năng nhắc người dùng hoàn tất đăng ký hay không. Ngưỡng vận hành là **ít nhất 70% người dùng mới hoàn tất đăng ký trong 48 giờ**. Tại thời điểm chốt, nguồn dữ liệu có:

- **1.200 người dùng mới đủ điều kiện**, đã đủ 48 giờ theo dõi.
- **780 người** được xác nhận hoàn thành trong 48 giờ.
- **300 người** được xác nhận không hoàn thành đúng hạn.
- **120 người** chưa xác minh được kết quả vì một nguồn tracking ngừng ghi sự kiện.
- Trong 120 kết quả chưa rõ, có **90 người dùng Android** và **30 người dùng iOS**; chưa có bằng chứng về tỷ lệ thành công thực sự của các nhóm thiếu.

Các con số phân nhóm chỉ mô tả **nhóm thiếu kết quả**, không cung cấp mẫu số đầy đủ của Android/iOS.

**Yêu cầu:**

1. Tính tỷ lệ trên nhóm đã biết kết quả. Vì sao không được gọi ngay đây là tỷ lệ chính thức của toàn cohort?
2. Tính khoảng thấp nhất và cao nhất của tỷ lệ toàn cohort khi không thêm giả định về 120 người chưa rõ trạng thái.
3. Xét ngưỡng 70%, dữ liệu hiện tại cho phép kết luận chắc rằng KPI đạt hay chưa đạt ngưỡng không?
4. Nếu giả định 50% của nhóm chưa rõ đã hoàn thành đúng hạn, tỷ lệ toàn cohort là bao nhiêu? Đây có phải kết quả thực đo không?
5. Vì sao không thể suy ra Android kém hơn iOS chỉ từ số người thiếu log 90 so với 30?
6. Nêu ba kiểm tra ưu tiên để xác minh tác động của lỗi trước khi quyết định mở rộng.
7. Viết một câu báo cáo cho người quyết định, có nêu giới hạn của kết luận.

### Gợi ý tự đối chiếu

1. Nhóm đã biết kết quả có **780 + 300 = 1.080** người. Tỷ lệ trong nhóm này là **780/1.080 ≈ 72,22%**. Vì 120 người chưa biết kết quả và có thể thiếu theo cơ chế không ngẫu nhiên, 72,22% chưa đại diện chắc chắn cho toàn bộ 1.200 người.
2. Nếu 120 người đều thất bại: **780/1.200 = 65,0%**. Nếu tất cả thành công: **(780 + 120)/1.200 = 75,0%**. Khoảng là **[65%, 75%]**.
3. **Không.** Ngưỡng 70% nằm trong khoảng khả dĩ; dữ liệu chưa phân biệt được tình huống đạt và chưa đạt.
4. Nếu 60/120 người thiếu được giả định thành công: **(780 + 60)/1.200 = 70,0%**. Đây là **kịch bản giả định**, không phải giá trị đã quan sát.
5. Số thiếu 90 và 30 không cho biết **tỷ lệ thiếu** nếu không có tổng số Android/iOS tương ứng; cũng không cho biết tỷ lệ hoàn tất của người chưa được ghi. Cần đối chiếu coverage theo thiết bị, phiên bản và khả năng ghi nhận.
6. Ví dụ: kiểm tra nguồn server/CRM để khôi phục kết quả; phân tích tỷ lệ thiếu theo thiết bị, phiên bản và thời gian; kiểm tra dữ liệu đến muộn, điều kiện đủ thời gian theo dõi và định nghĩa “hoàn thành”. Sau đó tính lại KPI cùng khoảng độ nhạy.
7. Có thể báo: “Trong 1.200 người dùng đủ điều kiện, 120 trường hợp chưa xác minh kết quả. Tỷ lệ hoàn thành toàn cohort có thể nằm từ 65% đến 75%, cắt qua ngưỡng 70%; hiện chưa đủ bằng chứng để khẳng định đạt mục tiêu, cần đối soát thêm trước quyết định mở rộng.”

## 16. Checklist đánh giá tác động lỗi dữ liệu

- [ ] Đã xác định người quyết định, KPI, ngưỡng hành động và mục tiêu phân tích.
- [ ] Định nghĩa tử số, mẫu số, grain, eligibility, cửa sổ và thời điểm chốt rõ ràng.
- [ ] Có danh sách loại lỗi và trường bị ảnh hưởng; không đồng nhất dòng lỗi với đơn vị lỗi.
- [ ] Kiểm tra thiếu, đếm trùng, sai nhãn, sai thời gian, join fanout và độ bao phủ.
- [ ] Đã xác định hướng lỗi làm thay đổi tử số/mẫu số hoặc đặc tính mẫu.
- [ ] Có nguồn hoặc mẫu đối chiếu đáng tin và ghi rõ giới hạn của nguồn đó.
- [ ] Tính sai lệch tuyệt đối, tương đối và theo điểm phần trăm khi phù hợp.
- [ ] Có đánh giá lỗi theo thời gian, nhóm quan trọng, nhánh thử nghiệm và nhóm ít quan sát.
- [ ] Với kết quả thiếu, đã phân biệt không biết với thất bại, và có phân tích độ nhạy.
- [ ] Các giả định sửa dữ liệu, loại trừ hoặc điền giá trị đã được ghi và kiểm tra.
- [ ] Kết luận thống kê nêu độ bất định; không dùng p-value để che giấu thiên lệch đo lường.
- [ ] Đã kiểm tra KPI/kết luận có đổi phía ngưỡng hoặc đảo thứ tự ưu tiên không.
- [ ] Quyết định phát hành, sửa số liệu, giới hạn hành động hoặc trì hoãn có người phụ trách.
- [ ] Có kế hoạch ngăn tái phát tại nguồn/pipeline và tính lại những kỳ bị ảnh hưởng.
- [ ] Báo cáo cho người ra quyết định phân biệt kết quả kiểm chứng, kịch bản và điều chưa biết.

**Ghi nhớ:** Chất lượng dữ liệu chỉ có ý nghĩa trọn vẹn khi gắn với **độ tin cậy của chỉ số và quyết định**. Một tỷ lệ lỗi nhỏ vẫn có thể đảo kết luận, trong khi một lỗi dễ nhận thấy có thể không tác động đến câu hỏi đang xét. Nhà phân tích cần đo cơ chế sai lệch, lượng hóa ảnh hưởng, thử các giả định hợp lý và nói rõ khi bằng chứng chưa đủ để khuyến nghị hành động.
