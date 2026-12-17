# Phân biệt statistical uncertainty với sai lệch do thiết kế dữ liệu

Một bảng KPI cho biết **80% yêu cầu thuê được xác nhận đúng hạn**, với khoảng tin cậy 95% chỉ rộng vài điểm phần trăm. Nhà quản lý dự định mở rộng chiến dịch vì mục tiêu tối thiểu là 70%. Nhưng đối soát với nguồn nghiệp vụ cho thấy hệ thống chỉ ghi nhận đầy đủ nhóm yêu cầu dễ thành công; khi tính đúng toàn bộ quần thể, tỷ lệ chỉ là **60%**. Điều này không phải nghịch lý: khoảng tin cậy hẹp có thể mô tả rất chính xác **một tập dữ liệu được chọn hoặc đo sai**.

Bài học **“Phân biệt statistical uncertainty với sai lệch do thiết kế dữ liệu”** thuộc chương **Ước lượng và khoảng tin cậy** của module **DATA_ANALYTICS**. Trong quy trình chuyển câu hỏi kinh doanh thành kế hoạch phân tích bằng Python hoặc R, nhà phân tích phải tách hai vấn đề:

- **Statistical uncertainty — độ bất định thống kê:** Nếu áp dụng lại cơ chế lấy mẫu hoặc thu thập được mô hình hóa, **ước lượng sẽ dao động bao nhiêu** do ngẫu nhiên và lượng thông tin hữu hạn?
- **Sai lệch do thiết kế dữ liệu — data-design bias hoặc measurement/selection bias:** **Đại lượng đang được ghi nhận, chọn vào phân tích hoặc định nghĩa** có khác đại lượng kinh doanh thực sự cần biết theo cách có hệ thống không?

Một phương pháp tính sai số chuẩn, bootstrap, kiểm định giả thuyết hoặc khoảng tin cậy có thể xử lý **một số nguồn biến động ngẫu nhiên** dưới những giả định xác định. Nó **không tự sửa** tracking thiếu, mẫu chọn sai, mốc thời gian không tương đương, JOIN nhân dòng, định nghĩa thành công sai hoặc các nhóm không được quan sát.

## Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **ước lượng điểm**, **độ bất định lấy mẫu**, **độ bất định do mô hình** và **sai lệch có hệ thống**; hiểu chúng có thể cùng tồn tại.
2. Nêu đúng **đại lượng đích (estimand)**, quần thể, đơn vị, mẫu số, thời điểm và cơ chế ghi nhận trước khi đọc khoảng tin cậy.
3. Giải thích vì sao mẫu lớn hoặc khoảng tin cậy hẹp **không chứng minh chỉ số đúng hoặc dữ liệu đại diện**.
4. Nhận diện coverage bias, selection bias, nonresponse, missing outcomes, lỗi đo lường, lỗi JOIN, sai nhãn, sai thời gian và điều kiện hóa không phù hợp.
5. Phân biệt **khoảng tin cậy thống kê** với **khoảng giới hạn/độ nhạy do thiếu dữ liệu**.
6. Đánh giá sai lệch khác nhau giữa nhóm trong A/B testing, phân khúc và quan sát theo thời gian.
7. Dùng Python hoặc R thực hiện kiểm tra số học, khoảng tin cậy minh họa và kịch bản độ nhạy; diễn giải trong giới hạn giả định.
8. Đề xuất hành động đúng: **thu thêm mẫu**, **sửa nguồn/thiết kế**, **đối soát** hay **tạm hoãn kết luận** tùy lỗi đang chi phối.

## 1. Hai câu hỏi khác nhau: “ước lượng dao động?” và “đang đo đúng thứ cần đo?”

Giả sử nhóm kinh doanh muốn biết tỷ lệ các **yêu cầu thuê hợp lệ** được xác nhận trong **không quá 24 giờ**, trong một cohort cụ thể.

**Câu hỏi về statistical uncertainty:** Nếu quan sát một mẫu đại diện các yêu cầu theo một thiết kế rõ ràng, tỷ lệ quan sát có thể chênh lệch thế nào so với tỷ lệ của quần thể mục tiêu? Với cùng thiết kế, ước lượng thay đổi bao nhiêu giữa các mẫu ngẫu nhiên khác nhau?

**Câu hỏi về thiết kế dữ liệu:** Tệp log có chứa mọi yêu cầu hợp lệ không? Những yêu cầu thất bại có hay bị mất log hơn không? Đã loại yêu cầu test đúng chưa? Có yêu cầu mới tạo chưa đủ 24 giờ không? Một request_id có bị tính nhiều lần sau khi JOIN sự kiện không?

Nếu log đã bỏ sót có hệ thống những yêu cầu thất bại, việc tính khoảng tin cậy từ các yêu cầu **còn được ghi nhận** chỉ phản ánh bất định **có điều kiện trên cơ chế dữ liệu đã chọn**. Nó không chứng minh tỷ lệ của toàn bộ cohort đã được đo chính xác.

| Khía cạnh | Statistical uncertainty | Sai lệch do thiết kế dữ liệu |
| --- | --- | --- |
| Vấn đề chính | Dao động ngẫu nhiên của ước lượng | Chênh có hệ thống giữa đại lượng được đo và đại lượng cần biết |
| Nguồn | Lấy mẫu hữu hạn, kết quả ngẫu nhiên, nhiễu mô hình, phụ thuộc | Coverage, selection, nonresponse, sai nhãn, sai đơn vị, ghi nhận thiếu, sai thời gian, JOIN |
| Khi tăng mẫu hợp lệ | Thường giảm độ bất định lấy mẫu | **Không bảo đảm giảm sai lệch** |
| Dấu hiệu | SE lớn, khoảng tin cậy rộng, ước lượng không ổn định | Đối soát nguồn lệch, tỷ lệ mất log khác nhóm, nhãn/denominator không đúng |
| Phương pháp xử lý | Thiết kế mẫu, tăng đơn vị độc lập, phương sai đúng thiết kế | Sửa định nghĩa và pipeline, bổ sung nguồn, kiểm toán, weighting hoặc mô hình thiếu dữ liệu với giả định |
| Kết luận cần tránh | “Khoảng rộng nghĩa là KPI sai” | “Khoảng hẹp nghĩa là KPI đúng” |

**Cả hai có thể cùng xảy ra.** Một nguồn có 200 dòng vừa thiếu dữ liệu có hệ thống vừa có SE cao. Sau khi sửa nguồn, SE có thể tăng hoặc giảm tùy cấu trúc và số đơn vị hợp lệ; không được xem SE lớn hơn là thất bại nếu nó phản ánh thực trạng chính xác hơn.

## 2. Bắt đầu bằng estimand: xác định đối tượng và phép đo

**Estimand** là đại lượng quần thể mà phân tích thực sự cần ước lượng. Nếu chưa xác định estimand, ta khó biết “bias” đang là sai lệch **so với điều gì**.

Ví dụ một metric contract:

| Thành phần | Quy tắc minh họa |
| --- | --- |
| Quyết định kinh doanh | Có đạt ngưỡng 70% yêu cầu xác nhận trong 24 giờ để mở rộng chiến dịch không? |
| Quần thể đích | Tất cả yêu cầu thuê hợp lệ tạo trong kỳ được chọn |
| Đơn vị phân tích | Một `request_id` duy nhất, không phải event |
| Điều kiện đủ tư cách | Không phải test, không bị loại theo chính sách đã chốt |
| Cohort | Tạo từ 01/05/2027 00:00 đến trước 08/05/2027 00:00 theo giờ Việt Nam |
| Cửa sổ kết quả | Xác nhận hợp lệ trong 24 giờ sau khi tạo |
| Thời điểm chốt | Đủ thời gian quan sát và đủ độ trễ nạp được xác minh |
| Mẫu số | Số request_id đủ điều kiện, trưởng thành |
| Tử số | Số request_id trong mẫu số có xác nhận đúng hạn |
| Đối soát | Nguồn tạo request độc lập với nguồn ghi nhận xác nhận |
| Phân khúc | Kênh/thiết bị/khách mới–quay lại có hiệu lực lúc tạo yêu cầu |

Đại lượng đích:

\[
p^*=
\frac{\text{số yêu cầu hợp lệ xác nhận trong 24 giờ}}
{\text{tổng số yêu cầu hợp lệ, đủ thời gian quan sát}}.
\]

Đây là **tỷ lệ theo yêu cầu**, không phải tỷ lệ theo người dùng hoặc theo sự kiện xác nhận. Nếu một khách tạo năm yêu cầu thì đóng góp năm mẫu số theo định nghĩa này. Nếu câu hỏi cần “bao nhiêu **người dùng** có ít nhất một yêu cầu được xác nhận?”, đó là **một estimand khác**.

### 2.1. Sơ đồ từ quần thể tới chỉ số được công bố

~~~text
Quần thể yêu cầu thuê hợp lệ trong kỳ
                |
                |  Coverage và chọn nguồn
                v
Các yêu cầu hiện diện trong hệ thống truy xuất
                |
                |  Loại test, khớp khóa, xác định cohort
                v
Các dòng đủ điều kiện sau xử lý
                |
                |  Ghi nhận trạng thái, thời gian, JOIN/aggregate
                v
Tử số và mẫu số đo được
                |
                |  Ước lượng và phương pháp thống kê
                v
KPI + SE + khoảng tin cậy + diễn giải
~~~

Sai lệch có thể xuất hiện **ở bất kỳ bước nào trước phép tính SE**. Tính SE chính xác cho tử số/mẫu số bị sai không làm biến mất sai lệch đó.

### 2.2. Phân biệt ba đối tượng thường bị gộp làm một

1. **Quần thể đích:** Toàn bộ yêu cầu hợp lệ theo câu hỏi kinh doanh.
2. **Quần thể được bao phủ bởi nguồn:** Những yêu cầu hệ thống có thể ghi/tra cứu được.
3. **Mẫu thực sự dùng để tính:** Các dòng còn lại sau khi JOIN, loại thiếu, lọc ngày, phân nhóm và xử lý dữ liệu.

Nếu ba đối tượng khác nhau, người viết báo cáo phải **giải thích sự khác biệt**. Không được thay từ “trong bảng log” thành “toàn bộ khách hàng” mà không có bằng chứng coverage.

## 3. Công thức: biến động lấy mẫu, sai lệch và sai số bình phương trung bình

Giả sử \(\theta\) là đại lượng đích cố định và \(\hat\theta\) là ước lượng phụ thuộc vào quy trình lấy mẫu.

**Bias theo cơ chế lấy mẫu/mô hình** được định nghĩa:

\[
\operatorname{Bias}(\hat\theta)
=
E[\hat\theta]-\theta.
\]

**Variance của ước lượng**:

\[
\operatorname{Var}(\hat\theta)=
E\left[
(\hat\theta-E[\hat\theta])^2
\right].
\]

Hai đại lượng tạo thành **mean squared error (MSE)**:

\[
\boxed{
E[(\hat\theta-\theta)^2]
=
\operatorname{Var}(\hat\theta)
+
\operatorname{Bias}(\hat\theta)^2.
}
\]

Công thức này có giá trị khái niệm quan trọng: **ước lượng ít dao động** chưa chắc **gần đúng đại lượng đích**. Một estimator có variance rất nhỏ vẫn có MSE lớn nếu bias lớn.

### 3.1. Không dùng bias và variance như hai tên khác nhau cho cùng lỗi

- Nếu các lần lấy mẫu ngẫu nhiên hợp lệ cho tỷ lệ 49%, 51%, 50%, 52% quanh đúng 50%, ta đang nhìn **biến động lấy mẫu**.
- Nếu mọi lần trích xuất đều bỏ 40% yêu cầu thất bại và thường báo khoảng 80% dù tỷ lệ đúng là 60%, ta có vấn đề **cơ chế chọn/đo**.
- Nếu chỉ lấy ít yêu cầu từ chính nguồn lỗi ấy, có thể có **cả hai**.
- Nếu cùng một snapshot được chạy lại mà code cho cùng con số sai, đó là **tái lập một sai lệch**, không phải bằng chứng đúng.

Bias theo công thức là **kỳ vọng qua những lần lặp lại quy trình**, không nhất thiết bằng chênh lệch của một ước lượng đơn lẻ so với chân trị. Trong thực tế \(\theta\) thường không biết nên bias không thể đo trực tiếp chỉ từ một bảng phân tích; cần nguồn đối soát, thiết kế kiểm toán hoặc giả định đủ bảo vệ.

### 3.2. Sự phụ thuộc ảnh hưởng variance nhưng chưa chắc bias

Nếu 1.000 event đến từ 100 người dùng, các event trong cùng người có thể tương quan. Khi đó **công thức SE giả định 1.000 event độc lập có thể sai**. Điều này là vấn đề **ước lượng variance theo thiết kế phụ thuộc**; bản thân sự phụ thuộc chưa tự chứng minh trung bình bị lệch.

Ngược lại, nếu một số người dùng phát sinh 100 event và người khác chỉ một event, dùng trung bình event để trả lời “trung bình người dùng” sẽ tạo **sai estimand/trọng số**. Đây là vấn đề định nghĩa và thiết kế, không thể chữa chỉ bằng cluster-robust SE.

## 4. Khoảng tin cậy 95% nói gì, và không nói gì?

Trong mô hình mẫu Bernoulli độc lập có cùng xác suất thành công \(p\), với \(x\) thành công trong \(n\) quan sát:

\[
\hat p=\frac{x}{n},
\qquad
\widehat{SE}(\hat p)\approx
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Khoảng dạng chuẩn 95% thường được minh họa:

\[
\hat p\pm1{,}96\widehat{SE}(\hat p).
\]

**Diễn giải frequentist đúng:** Nếu lặp lại cách lấy mẫu và xây khoảng dưới cùng điều kiện của phương pháp, khoảng **được thiết kế để chứa tham số đích với tần suất xấp xỉ 95%**. Sau khi đã quan sát dữ liệu, tham số quần thể được coi cố định; không nên viết rằng “có xác suất 95% tham số nằm trong khoảng cụ thể vừa tính” theo diễn giải frequentist thông thường.

Để đạt mức bao phủ được kỳ vọng, cần phù hợp các điều kiện như:

- Nguồn và khung lấy mẫu thực sự liên quan **đại lượng đích**.
- Đơn vị độc lập hoặc phương pháp phương sai đã điều chỉnh đúng thiết kế.
- Các giả định mô hình và cách xử lý dữ liệu thiếu thích hợp.
- Phương pháp khoảng phù hợp cỡ mẫu và tỷ lệ, không lạm dụng xấp xỉ chuẩn với n rất nhỏ hay p gần 0/1.
- Không âm thầm chọn khoảng/kết quả theo hàng chục phân tích sau khi xem dữ liệu rồi gắn cùng diễn giải xác nhận.

**95% không có nghĩa:** 95% dữ liệu nằm trong khoảng; 95% dự báo tương lai đúng; 95% kết luận chính sách chính xác; nguồn dữ liệu có 95% chất lượng; hoặc đã loại được sai lệch hệ thống.

Khi cần khoảng cho tỷ lệ Bernoulli độc lập, **Wilson interval** thường có tính chất tốt hơn khoảng Wald đơn giản ở các trường hợp n vừa/nhỏ. Với lấy mẫu phức tạp, dữ liệu phụ thuộc, trọng số hoặc thiết kế A/B cụ thể, phải chọn phương pháp suy luận phù hợp.

## 5. Ví dụ xuyên suốt: khoảng tin cậy hẹp nhưng đo sai quần thể

*Tất cả dữ kiện sau là giả định học tập, không phải số liệu của một công ty.*

Một nguồn nghiệp vụ chuẩn ghi nhận **2.000 yêu cầu hợp lệ** trong cohort, có đủ 24 giờ quan sát. Sau khi đối soát kết quả thực, trong quần thể này có:

| Trạng thái | Được ghi trong bảng dùng phân tích | Bị bỏ sót khỏi bảng phân tích | Tổng thật |
| --- | ---: | ---: | ---: |
| Xác nhận đúng hạn | 800 | 400 | **1.200** |
| Không xác nhận đúng hạn | 200 | 600 | **800** |
| **Tổng yêu cầu** | **1.000** | **1.000** | **2.000** |

**Tỷ lệ tính từ bảng phân tích**:

\[
\hat p_{\mathrm{logged}}=\frac{800}{1.000}=\boxed{80\%}.
\]

**Tỷ lệ đúng của quần thể nghiệp vụ đã đối soát**:

\[
p^*=\frac{1.200}{2.000}=\boxed{60\%}.
\]

Sai lệch giữa hai số là **+20 điểm phần trăm**; bảng log **ưu tiên tương đối** những yêu cầu thành công. Cụ thể, tỷ lệ được ghi trong log ở nhóm thành công là \(800/1.200\approx66{,}67\%\), còn ở nhóm không thành công là \(200/800=25\%\). Cơ chế ghi nhận rõ ràng **khác nhau theo Y**.

### 5.1. Nếu tính khoảng tin cậy trên 1.000 dòng đã ghi

Giả sử nhà phân tích **sai lầm** khi coi 1.000 dòng như mẫu Bernoulli ngẫu nhiên đại diện cho 2.000 yêu cầu. Công thức SE độc lập:

\[
\widehat{SE}_{\mathrm{naive}}
=
\sqrt{\frac{0{,}8(0{,}2)}{1.000}}
\approx0{,}01265.
\]

Biên 95% xấp xỉ:

\[
1{,}96\times0{,}01265\approx0{,}02479.
\]

Khoảng Wald minh họa:

\[
[0{,}8-0{,}02479;\ 0{,}8+0{,}02479]
\approx\boxed{[77{,}52\%;82{,}48\%]}.
\]

Khoảng này **không chứa 60%**, vì **giả định lấy mẫu đại diện cho quần thể đích không đúng**. Đây không phải bằng chứng công thức nhân chia bị sai: công thức đã tính độ dao động **có điều kiện trên giả định sai**.

### 5.2. Hệ quả quyết định

Ngưỡng triển khai chiến dịch là **70%**:

- Dựa vào bảng log: **80%**, có vẻ vượt ngưỡng.
- Dựa vào quần thể đã đối soát: **60%**, **không đạt ngưỡng**.

Nếu tiếp tục thu **100.000 dòng từ cùng cơ chế ưu tiên yêu cầu thành công**, khoảng tin cậy quanh tỷ lệ nguồn lệch có thể còn hẹp hơn, nhưng quyết định dựa trên nó vẫn có thể sai. **Thu nhiều dữ liệu sai cách không thay thế sửa thiết kế dữ liệu.**

### 5.3. Một cảnh báo về cách dùng từ “truth”

Trong thực tế, nguồn nghiệp vụ “chuẩn” cũng có thể có lỗi. Ví dụ này chỉ giả định đã xác minh được đầy đủ 2.000 yêu cầu và kết quả để minh họa bias. Khi làm thật, phải ghi **bằng chứng đối soát**, phạm vi và độ tin cậy của nguồn tham chiếu; không tự khẳng định database nào là chân lý chỉ vì tên của nó.


## 6. Các cơ chế làm dữ liệu sai lệch có hệ thống

Điểm chung của các sai lệch sau là **dữ liệu được quan sát không còn đại diện đúng cho biến hoặc quần thể đích**. Chúng không đơn giản là “nhiễu ngẫu nhiên lớn”.

| Loại sai lệch | Ví dụ DATA_ANALYTICS | Dấu hiệu hoặc phép kiểm tra |
| --- | --- | --- |
| **Coverage bias** | Chỉ có log người dùng đăng nhập, thiếu khách thao tác ở kênh offline | So tổng đơn vị theo kênh với nguồn nghiệp vụ độc lập |
| **Selection bias** | Chỉ phân tích yêu cầu có nhà cung cấp phản hồi | So đặc điểm nhóm được giữ và bị loại; xem điều kiện chọn có liên quan outcome |
| **Nonresponse bias** | Người không hài lòng ít trả lời khảo sát hơn | So tỷ lệ trả lời và đặc điểm người trả lời/không trả lời |
| **Measurement error** | Sự kiện “nhấn nút xác nhận” bị coi là “xác nhận thành công” | Đối chiếu định nghĩa sự kiện với trạng thái server |
| **Missing outcomes** | Lỗi SDK khiến xác nhận trên Android không được gửi | Tính tỷ lệ thiếu theo thiết bị, phiên bản, ngày |
| **Misclassification** | Khách quay lại bị gắn là khách mới theo nhãn hiện tại | Tái dựng trạng thái có hiệu lực lúc xảy ra yêu cầu |
| **Join fanout** | Một request nối với nhiều event và bị nhân bản trong mẫu số | Đếm khóa trước/sau JOIN; kiểm tra một dòng mỗi đơn vị |
| **Survivorship bias** | Chỉ xét tài sản còn hoạt động, bỏ tài sản bị gỡ vì hiệu quả kém | Xác định quần thể gốc và trạng thái ngừng hoạt động |
| **Temporal bias** | Nhóm mới chưa đủ cửa sổ 24 giờ nhưng được coi thất bại | Đối chiếu độ trưởng thành và ingestion latency |
| **Confounding** | Khách từ kênh B chủ yếu là khách quay lại nên tỷ lệ cao | So cơ cấu trước phân bổ và kết quả trong các nhóm phù hợp |
| **Data leakage** | Dùng hạng thành viên sau giao dịch để phân tích khả năng chuyển đổi trước đó | Kiểm tra thời điểm có thể biết biến X |
| **Duplicate identity** | Một người có nhiều ID; một giao dịch bị gửi lặp sau retry | Đối soát định danh và khóa nghiệp vụ |

Không phải tất cả đều có cùng cách xử lý. **Sửa lỗi ghi nhận** có thể yêu cầu kỹ thuật; **selection bias** có thể cần thay khung dữ liệu; **confounding** cần thiết kế so sánh phù hợp; **phụ thuộc trong người dùng** chủ yếu đòi hỏi phương pháp variance đúng thiết kế nếu estimand đã phù hợp.

### 6.1. Sai lệch có thể tồn tại ngay khi dữ liệu không thiếu trường nào

Một bảng có 100% các cột `request_id`, `channel` và `confirmed_24h` không null vẫn có thể sai vì:

- Hệ thống chưa bao giờ đưa các yêu cầu không xác nhận vào bảng.
- Các yêu cầu không có log bị mất **trước khi xuất hiện trong bảng**.
- Một dòng “confirmed = 0” được tạo từ thiếu dữ liệu chứ không từ thất bại đã xác minh.
- Khách offline không thuộc coverage, dù không có một giá trị NULL nào.
- Phân nhóm được lấy từ trạng thái hiện tại thay cho trạng thái thời điểm sự kiện.

Do đó, **completeness ở cấp cột không đồng nghĩa coverage của quần thể**.

## 7. Dữ liệu thiếu: MCAR, MAR, MNAR và giới hạn suy luận

Gọi \(R=1\) nếu outcome được quan sát đầy đủ, \(R=0\) nếu thiếu. Cách thiếu xảy ra quan trọng hơn chỉ đếm tổng số ô NULL.

**MCAR — Missing Completely At Random:** Trong mô hình, xác suất thiếu không phụ thuộc vào biến đã đo hay chưa đo. Ví dụ một cơ chế mất ngẫu nhiên hoàn toàn không thiên lệch theo người, thiết bị, hành vi hoặc kết quả. Đây là giả định mạnh và cần xem xét từ quy trình thu thập, không thể xác nhận chắc chắn chỉ bằng một bảng.

**MAR — Missing At Random:** Sau khi điều kiện hóa trên các biến đã quan sát phù hợp, khả năng thiếu không còn phụ thuộc vào giá trị outcome chưa quan sát. Ví dụ tỷ lệ thiếu khác theo loại thiết bị đã được ghi đầy đủ; với điều kiện mô hình đúng và còn đủ dữ liệu ở từng nhóm, có thể cân nhắc mô hình hóa/imputation/weighting sử dụng thiết bị.

**MNAR — Missing Not At Random:** Sau khi đã xét các biến quan sát, khả năng thiếu vẫn phụ thuộc vào outcome chưa biết hoặc cơ chế không quan sát được. Ví dụ người rất không hài lòng có xu hướng không trả lời khảo sát **ngay cả trong các nhóm đặc tính đã đo**. Không thể xác định chính xác phân phối phần thiếu bằng dữ liệu đã quan sát đơn thuần mà không có giả định bổ sung, nguồn ngoài hoặc nghiên cứu kiểm chứng.

Một cách đặt câu hỏi thực tế:

> “Tỷ lệ thiếu outcome có phụ thuộc vào thiết bị, cohort, kênh, lịch sử khách hàng, độ trễ nạp hay chính khả năng thành công không?”

**Không tự xem MAR là đã được chứng minh chỉ vì có thể xây mô hình tốt từ dữ liệu quan sát.** Cơ chế thiếu thường không thể được kiểm định đầy đủ từ những outcome không có.

### 7.1. Vì sao complete-case analysis có thể sai?

Nếu bỏ mọi dòng thiếu kết quả rồi tính tỷ lệ, estimator mô tả **người còn dữ liệu**, không nhất thiết mô tả **toàn bộ người đủ điều kiện**.

Cách bỏ dòng có thể chấp nhận cho một mục tiêu/giả định nhất định, nhưng nếu người không chuyển đổi dễ mất log hơn thì complete-case rate sẽ cao lên. Cần báo:

- Bao nhiêu người/yêu cầu có kết quả hợp lệ?
- Bao nhiêu bị thiếu và thiếu ở nhóm nào?
- Có nguồn khác xác minh outcome không?
- Những người bị loại khác gì với người được giữ?
- Kết luận còn đúng dưới các kịch bản hợp lý cho phần thiếu không?

### 7.2. Không được dùng một hệ số hiệu chỉnh chung cho mọi kiểu thiếu

Giả sử mất log trên một thiết bị. Nếu chỉ nhân tỷ lệ quan sát lên một hệ số để “bù” mà không biết cơ chế mất hoặc phân phối outcome, kết quả có thể sai thêm.

Nếu muốn dùng **inverse probability weighting** hoặc multiple imputation, cần định nghĩa rõ xác suất được quan sát, các biến giải thích, giả định thiếu dữ liệu, khả năng có dữ liệu trong mọi nhóm cần suy luận (*positivity*) và phương pháp đánh giá độ nhạy. Các kỹ thuật này không tự khôi phục thông tin bị thiếu theo MNAR.

## 8. Khoảng giới hạn do thiếu outcome không phải khoảng tin cậy

Khi đã biết **tổng số đơn vị đủ điều kiện** nhưng outcome của một số đơn vị chưa xác định, có thể báo **khoảng giới hạn toán học** không đòi hỏi đoán cơ chế thiếu.

Ví dụ độc lập với phần 5: một cohort có đúng **1.000 yêu cầu hợp lệ**, từ nguồn nghiệp vụ đã đối soát. Trong đó:

| Trạng thái outcome | Số yêu cầu |
| --- | ---: |
| Xác nhận đúng hạn đã xác minh | **600** |
| Không xác nhận đúng hạn đã xác minh | **300** |
| Outcome chưa rõ vì thiếu dữ liệu | **100** |
| **Tổng** | **1.000** |

Tỷ lệ trên **900 yêu cầu đã biết outcome** là \(600/900=66{,}67\%\). Nhưng đó là tỷ lệ **trong nhóm có dữ liệu**, không nhất thiết là tỷ lệ toàn cohort.

Nếu cả 100 yêu cầu chưa rõ đều thất bại:

\[
p_{\min}=\frac{600}{1.000}=\boxed{60\%}.
\]

Nếu cả 100 yêu cầu chưa rõ đều thành công:

\[
p_{\max}=\frac{600+100}{1.000}=\boxed{70\%}.
\]

Vì thế, không giả định thêm gì về outcome thiếu, tỷ lệ đúng của cohort nằm trong **[60%, 70%]**, miễn tổng 1.000 và phân loại 600/300 đã được xác minh chính xác.

**[60%, 70%] là khoảng giới hạn nhận dạng do chưa biết dữ liệu**, không phải “khoảng tin cậy 95%”. Nó nói những giá trị **còn có thể xảy ra về mặt logic** trong cohort với các thông tin đang có; không gán xác suất 95% cho sự kiện đó.

### 8.1. Phân tích độ nhạy với tỷ lệ thành công ở nhóm thiếu

Gọi \(q\) là tỷ lệ thành công giả định trong 100 yêu cầu chưa biết:

\[
p(q)=\frac{600+100q}{1.000},
\qquad 0\le q\le1.
\]

| Giả định về nhóm thiếu | Số thành công ước tính trong nhóm thiếu | Tỷ lệ toàn cohort |
| --- | ---: | ---: |
| q = 0% | 0 | **60%** |
| q = 25% | 25 | **62,5%** |
| q = 50% | 50 | **65%** |
| q = 75% | 75 | **67,5%** |
| q = 100% | 100 | **70%** |

Ngưỡng kinh doanh là **65%**: kết luận đạt/không đạt **phụ thuộc vào q**. Nếu không có thông tin đáng tin để loại trừ các kịch bản ở hai phía ngưỡng, kết luận phù hợp là **chưa đủ căn cứ quyết định**.

Không được chọn q = 50% chỉ vì “nghe hợp lý”. Cần đối soát kỹ thuật, đánh giá thời gian trễ, kiểm tra nguồn khác hoặc thiết kế xác minh một mẫu outcome bị thiếu.

### 8.2. Có thể có cả hai loại bất định

Nếu 1.000 yêu cầu là **một mẫu** của quần thể lớn hơn, giới hạn [60%, 70%] chưa tính biến thiên lấy mẫu. Có thể cần trình bày **cả bất định do lấy mẫu và bất định do thiếu outcome** theo phương pháp phù hợp, thay vì nhập hai ý nghĩa khác nhau vào một khoảng rồi gọi “CI 95%”.

Ngược lại, nếu 1.000 là **toàn bộ cohort hữu hạn đã được đối soát**, khoảng giới hạn này chủ yếu phản ánh **không biết kết quả**, không phải lấy mẫu ngẫu nhiên các yêu cầu trong cohort.

## 9. Mẫu số, cửa sổ thời gian và độ trễ: những “bias” dễ bị che giấu

Một KPI dạng tỷ lệ có thể thay đổi hoàn toàn nếu mẫu số bị định nghĩa hoặc trích xuất sai.

### 9.1. Chưa đủ thời gian quan sát không phải thất bại

Giả sử mục tiêu là xác nhận trong 24 giờ. Tại thời điểm chốt 12:00, một yêu cầu tạo lúc 10:00 cùng ngày mới có 2 giờ theo dõi.

- Nếu KPI là **tỷ lệ xác nhận hoàn chỉnh trong 24 giờ**, yêu cầu này **chưa đủ điều kiện mẫu số**.
- Không được tự gán thành công = 0 rồi đưa vào mẫu số.
- Nếu hệ thống có sự kiện đến muộn, cần chờ **cả cửa sổ nghiệp vụ lẫn độ trễ pipeline** theo chính sách nguồn.

Nếu kênh A có nhiều yêu cầu mới hơn kênh B, việc bỏ qua độ trưởng thành có thể làm A trông kém hiệu quả dù hành vi thật tương đương.

### 9.2. Phân biệt event time, processing time và snapshot time

| Mốc | Ý nghĩa | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **event_time** | Thời điểm sự kiện nghiệp vụ xảy ra | Cần timezone, đồng hồ nguồn và event hợp lệ |
| **ingested_at** | Thời điểm dữ liệu đến pipeline/kho | Dễ lệch cohort nếu dùng thay ngày xảy ra |
| **as_of_at** | Mốc trạng thái dữ liệu được chốt để phân tích | Kỳ khác nhau khi bảng được backfill |
| **created_at + horizon** | Khi một đơn vị đủ cơ hội xuất hiện kết quả | Không trưởng thành sẽ làm tỷ lệ bị hạ giả |

Cửa sổ cohort thường nên được viết dưới dạng **nửa mở** \([t_0,t_1)\): bao gồm thời điểm bắt đầu, loại trừ thời điểm kết thúc. Điều này tránh đếm trùng chính ranh giới ngày giữa hai kỳ.

### 9.3. Không phải mọi thay đổi mẫu số đều là lỗi

Nếu phân tích chủ động chuyển mục tiêu từ “tất cả request” sang “request đến từ khách mới”, mẫu số giảm nhưng đó là **một estimand khác** có thể hợp lệ. Vấn đề là phải đổi nhãn KPI, mô tả quần thể và không so sánh với kỳ trước như thể định nghĩa giữ nguyên.

Sai lệch do thiết kế phát sinh khi **dữ liệu dùng để ước lượng không tương ứng với estimand được tuyên bố**, không phải vì mọi cách lọc đều sai.

## 10. A/B testing: ngẫu nhiên hóa đúng vẫn có thể bị sai lệch đo lường

A/B testing thường giúp cân bằng các đặc điểm trước can thiệp **theo kỳ vọng khi ngẫu nhiên hóa hợp lệ**, nhưng vẫn có thể bị lỗi nếu outcome đo khác nhau giữa hai nhóm.

Ví dụ giả định **1.000 yêu cầu đủ điều kiện ở mỗi nhóm**, và source-of-truth độc lập đã xác minh:

| Nhóm | Yêu cầu hợp lệ | Thành công đúng hạn thực | Tỷ lệ thực |
| --- | ---: | ---: | ---: |
| A | 1.000 | 300 | **30%** |
| B | 1.000 | 320 | **32%** |

Chênh lệch thực mô tả là **B − A = +2 điểm phần trăm**.

Giả sử nhánh B có lỗi tracking làm mất **80 log thành công**, trong khi nguồn yêu cầu chuẩn vẫn ghi đủ 1.000 mẫu số và A được ghi đúng:

| Nhóm | Tử số ghi nhận trong dashboard | Mẫu số nguồn chuẩn | Tỷ lệ dashboard |
| --- | ---: | ---: | ---: |
| A | 300 | 1.000 | **30%** |
| B | 240 | 1.000 | **24%** |

Dashboard cho chênh lệch **B − A = −6 điểm phần trăm**, **đảo chiều** so với nguồn đã đối soát.

Thêm hàng triệu sự kiện từ cùng bộ SDK lỗi có thể thu hẹp SE giả định nhưng không khôi phục 80 thành công bị mất. Nếu thống kê trên dashboard chưa đối soát nguồn, việc kết luận “treatment gây giảm chuyển đổi” là không có căn cứ.

### 10.1. Những kiểm tra thiết kế A/B cần làm trước khi tính p-value

1. **Assignment:** Mỗi user_id hoặc đơn vị randomization được phân nhóm đúng một lần theo thiết kế.
2. **Eligibility:** Nhóm A/B có cùng điều kiện tham gia và cửa sổ thời gian quan sát tương đương.
3. **Sample ratio mismatch:** Số đơn vị trong A/B có phù hợp tỷ lệ phân bổ dự kiến không? Nếu không, điều tra trước khi diễn giải; đây là dấu hiệu kiểm tra, không tự chứng minh lỗi.
4. **Outcome definition:** Hai nhóm dùng cùng định nghĩa thành công, mã sự kiện và quy tắc xác nhận.
5. **Measurement parity:** Tracking và độ trễ log có khác nhau theo nhánh, thiết bị hoặc phiên bản ứng dụng không?
6. **Unit/duplicates:** Không dùng 10 lượt xem của cùng một người như 10 đơn vị độc lập nếu randomize theo người.
7. **Interference:** Người ở hai nhóm có thể ảnh hưởng lẫn nhau không?
8. **Analysis plan:** KPI chính, thời điểm dừng, phân khúc và phương pháp bất định có được xác định rõ trước khi xem kết quả không?

**Randomization không thay thế kiểm tra chất lượng dữ liệu.** Nó xử lý một số yếu tố gây nhiễu trong phân bổ treatment dưới những điều kiện nhất định, nhưng không đảm bảo một công cụ đo outcome hoạt động giống nhau ở hai nhánh.

## 11. Phân khúc và trọng số: tổng thể có thể trả lời câu hỏi khác so với trong nhóm

Một chênh lệch KPI có thể đến từ khác biệt **cơ cấu khách hàng**, không phải một lỗi phần mềm. Nhưng nếu người phân tích dùng nó để suy luận sai về “hiệu quả kênh”, đó là một **vấn đề thiết kế so sánh**.

Ví dụ giả định mới:

| Phân khúc | Kênh | Số yêu cầu | Thành công | Tỷ lệ |
| --- | --- | ---: | ---: | ---: |
| Khách mới | A | 80 | 32 | 40% |
| Khách mới | B | 20 | 6 | 30% |
| Khách quay lại | A | 20 | 18 | 90% |
| Khách quay lại | B | 80 | 64 | 80% |

Tổng quan sát:

- A: \((32+18)/(80+20)=50\%\).
- B: \((6+64)/(20+80)=70\%\).

Nhưng trong từng phân khúc, **A cao hơn B 10 điểm phần trăm**. Nguyên nhân số học: A có 80% khách mới; B chỉ 20% khách mới. Nhóm quay lại có tỷ lệ cơ sở cao hơn.

Nếu chuẩn hóa **cùng một cơ cấu tham chiếu 50% mới/50% quay lại**, các tỷ lệ mô tả theo trọng số là:

\[
p_A^{std}=0{,}5(0{,}40)+0{,}5(0{,}90)=\boxed{65\%},
\]

\[
p_B^{std}=0{,}5(0{,}30)+0{,}5(0{,}80)=\boxed{55\%}.
\]

Đây là trường hợp **quan hệ toàn bộ và trong phân khúc đảo chiều**, thường gọi là **nghịch lý Simpson**. Tuy nhiên:

- Kết quả thực đo toàn kênh **50% và 70% không tự sai**; nó mô tả **cơ cấu lưu lượng thật**.
- Kết quả chuẩn hóa 65% và 55% là **kịch bản mô tả với trọng số do ta chọn**.
- Không được kết luận “chuyển tất cả khách từ B sang A sẽ gây tăng tỷ lệ” nếu chưa có thiết kế và giả định suy luận nhân quả phù hợp.
- Không nên phân tầng tùy tiện theo biến **phát sinh sau treatment hoặc kết quả**, vì có thể gây selection/collider bias.

Đây là ví dụ về tầm quan trọng của **estimand, quần thể tham chiếu, trọng số và thiết kế so sánh**, không phải một vấn đề chỉ cần làm CI hẹp hơn.


## 12. Phụ thuộc giữa các quan sát: độ bất định bị tính sai, chưa chắc ước lượng điểm bị lệch

Một nhầm lẫn khác là cho rằng đã sửa toàn bộ vấn đề thiết kế dữ liệu khi thay sai số chuẩn độc lập bằng **cluster-robust standard error**. Thực tế cần phân biệt hai tình huống.

**Tình huống A — Estimand đúng, SE sai:** Ta muốn tỷ lệ thành công trên tất cả event; event cùng người có tương quan dương, nhưng nguồn ghi nhận đầy đủ và phép tính tử số/mẫu số đúng theo event. Ước lượng điểm có thể đúng đại lượng đích, trong khi **SE theo giả định độc lập bị thấp**.

**Tình huống B — Estimand sai:** Ta muốn tỷ lệ **người dùng** có ít nhất một thành công, nhưng lại tính tổng event thành công / tổng event. Người có nhiều event đóng góp nhiều hơn. Việc cluster theo user_id không biến tỷ lệ event thành tỷ lệ user; trước hết phải **đổi đúng tử số và mẫu số**.

### 12.1. Design effect minh họa

Giả định có **100 người dùng**, mỗi người có **10 event**, tổng 1.000 event, tỷ lệ thành công quan sát 50%. Các event trong cùng người có **intraclass correlation coefficient (ICC) = 0,2**, giữa các người độc lập, các cụm bằng nhau và mô hình phương sai trao đổi được phù hợp.

\[
DEFF=1+(m-1)\rho
=1+(10-1)(0{,}2)=\boxed{2{,}8}.
\]

\[
n_{\mathrm{eff}}\approx\frac{1.000}{2{,}8}
=\boxed{357{,}14}.
\]

Nếu dùng công thức SE độc lập cho tỷ lệ 50%:

\[
SE_{\mathrm{naive}}=
\sqrt{\frac{0{,}5(0{,}5)}{1.000}}
\approx\boxed{1{,}58\text{ điểm phần trăm}}.
\]

Điều chỉnh theo DEFF của mô hình:

\[
SE_{\mathrm{cluster}}\approx
SE_{\mathrm{naive}}\sqrt{2{,}8}
\approx\boxed{2{,}65\text{ điểm phần trăm}}.
\]

**n hiệu dụng 357 không phải số người dùng**: ví dụ vẫn có 100 người. Đây là cách quy đổi độ chính xác cho **trung bình event theo mô hình cụm đều đã nêu**, không phải một công thức có thể dùng chung mọi mẫu cụm hoặc phân phối trọng số.

### 12.2. Không đồng nhất design effect với bias

Phép tính ở trên cho thấy **phương sai ước lượng** có thể bị tính thấp, chứ không chứng minh tỷ lệ 50% bị sai. Nếu nguồn mất 30% event thất bại, ta lại có **measurement/selection bias**; cần sửa và đối soát nguồn **ngoài** việc tính cluster SE.

Nếu lấy mẫu có phân tầng, cụm không đều, các quan sát có tương quan theo nhiều chiều hoặc chuỗi thời gian có tự tương quan, cấu trúc SE cần phù hợp thiết kế. Không mặc định sử dụng \(1+(m-1)\rho\) cho tất cả.

## 13. Quy trình chẩn đoán: lỗi do ngẫu nhiên hay do thiết kế?

Thực hành tốt không bắt đầu bằng việc thử một hàm tính CI khác. Có thể đi theo bảy bước.

### Bước 1 — Ghi estimand và quyết định

Nêu quần thể đích, kỳ, đơn vị, tử số, mẫu số, độ trưởng thành, ngưỡng quyết định và người nhận. Nếu câu hỏi đang nhắm tới **người dùng**, không cho phép KPI được trình bày dưới tên “người dùng chuyển đổi” khi mẫu số là event.

### Bước 2 — Dựng data lineage và cơ chế quan sát

Vẽ đường đi từ hệ thống nghiệp vụ tới bảng phân tích:

- Đơn vị nào được tạo tại nguồn?
- Có thể thiếu **toàn bộ một đơn vị** trước khi vào log không?
- Dữ liệu nạp bằng batch hoặc streaming, có độ trễ gì?
- Có JOIN một–nhiều và nhân bản ID không?
- Outcome có được ghi với cùng logic trên web, iOS, Android?
- Nhãn nhóm có hiệu lực tại thời điểm cần phân tích không?

**Không thể đánh giá coverage chỉ bằng COUNT(*) trên bảng đã bị thiếu nguồn.**

### Bước 3 — Đối soát với nguồn tham chiếu độc lập khi có thể

Tính số đơn vị theo ngày, thiết bị, kênh và phân khúc ở ít nhất hai nguồn có nguyên lý ghi nhận khác nhau nếu được phép.

Ví dụ:

| Kiểm tra | Tại nguồn nghiệp vụ | Tại bảng phân tích | Câu hỏi |
| --- | ---: | ---: | --- |
| Số request_id hợp lệ | 2.000 | 1.000 | 1.000 request mất ở bước nào? |
| Số thành công | 1.200 | 800 | Thành công ghi nhận đủ hơn thất bại? |
| Số không thành công | 800 | 200 | Vì sao mất nhiều ở nhóm này? |
| Tỷ lệ ghi nhận thành công | — | 800/1.200 ≈ 66,67% | Có ưu tiên ghi event thành công? |
| Tỷ lệ ghi nhận thất bại | — | 200/800 = 25% | Có cơ chế chọn mẫu khác nhau theo Y? |

Cần nhớ nguồn tham chiếu cũng cần được xác minh. Nếu không có nguồn đủ độc lập, ghi **không thể xác nhận coverage** và chuyển sang kiểm toán mẫu/quy trình hoặc phân tích độ nhạy.

### Bước 4 — Định lượng thiếu và sai lệch theo nhóm

Báo cả **mẫu số nguồn**, **số có outcome**, **số chưa biết**, tỷ lệ thiếu theo thiết bị, cohort, kênh, phiên bản và kết quả có thể đối soát. Tìm những nhóm có coverage khác biệt trước khi so sánh KPI.

Không đủ khi chỉ nói “tỷ lệ NULL toàn bảng = 2%”: nếu 2% ấy tập trung ở nhánh thử nghiệm hoặc nhóm hiếm nhưng quan trọng, nó có thể quyết định chiều kết luận.

### Bước 5 — Tính statistical uncertainty đúng thiết kế

Sau khi nêu rõ quần thể dữ liệu đang dùng và những hạn chế:

- Số đơn vị độc lập là bao nhiêu?
- Có lặp trong người, tài sản, chi nhánh, thời gian?
- Mẫu được chọn ngẫu nhiên, phân tầng, theo cụm hay là toàn bộ kỳ?
- CI nào phù hợp tỷ lệ/mẫu nhỏ/trọng số?
- Với A/B, đơn vị randomization và analysis có tương thích?
- SE đang thể hiện **biến thiên qua những lần lấy mẫu giả định nào**?

Không che dấu nguồn lệch trong một SE ước lượng đầy đủ số chữ số thập phân.

### Bước 6 — Phân tích độ nhạy trước ngưỡng kinh doanh

Nếu còn outcome thiếu, lập khoảng giới hạn và các kịch bản. Nếu nghi sai nhãn, tính kịch bản theo tỷ lệ sai phân loại có cơ sở. Nếu do selection, cân nhắc đánh giá từ một mẫu kiểm toán độc lập hoặc mô hình trọng số với giả định minh bạch.

Đặt câu hỏi: **“Kết luận có đổi khi thay những giả định chưa chắc chắn trong phạm vi hợp lý không?”**

Nếu tỷ lệ 60–70% vắt qua ngưỡng 65%, không nên tuyên bố chắc chắn đạt/không đạt. Cần xác minh phần thiếu hoặc xây quy tắc quyết định có tính tới rủi ro.

### Bước 7 — Báo cáo tách biệt và đề xuất hành động

Kết quả nên có ba phần **không trộn lẫn**:

1. **Ước lượng và bất định thống kê** theo một mô hình/mẫu rõ ràng.
2. **Rủi ro bias/độ bao phủ/đo lường** còn tồn tại, kèm bằng chứng.
3. **Độ nhạy và hành động cần thiết** để ra quyết định.

Khi nguồn chưa đủ tin cậy, kết luận tốt có thể là **chưa ra quyết định sản phẩm, ưu tiên sửa tracking trước**.

## 14. Python: tái tạo ví dụ CI hẹp, nguồn lệch và khoảng độ nhạy

Đoạn mã này **tự chứa**, dùng các số giả định trong bài, không cần đọc dữ liệu nội bộ. Mục đích là **phân biệt đầu ra** và gắn nhãn chính xác. Dùng thư viện chuẩn Python và pandas cho bảng kịch bản; không dựa vào notebook đã có sẵn biến.

### 14.1. Hàm Wilson interval cho tỷ lệ nhị thức độc lập

Một ví dụ lựa chọn khi dữ liệu thực sự có thiết kế Bernoulli độc lập và mục tiêu là tỷ lệ của quần thể phù hợp:

~~~python
from math import sqrt
import pandas as pd


def wilson_interval(successes: int, trials: int, z: float = 1.96):
    """Wilson score interval minh họa cho tỷ lệ Bernoulli độc lập."""
    if not (
        isinstance(successes, int)
        and isinstance(trials, int)
        and 0 <= successes <= trials
        and trials > 0
    ):
        raise ValueError("Cần 0 <= successes <= trials và trials > 0")

    p = successes / trials
    denominator = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denominator
    radius = (
        z
        * sqrt(
            p * (1 - p) / trials
            + z * z / (4 * trials * trials)
        )
        / denominator
    )
    return center - radius, center + radius


# Bảng log đã chọn sai cơ chế:
logged_success = 800
logged_failure = 200
logged_n = logged_success + logged_failure

# Nguồn nghiệp vụ đối soát độc lập:
omitted_success = 400
omitted_failure = 600

true_success = logged_success + omitted_success
true_failure = logged_failure + omitted_failure
true_n = true_success + true_failure

logged_rate = logged_success / logged_n
verified_rate = true_success / true_n
ci_if_independent = wilson_interval(logged_success, logged_n)

print("Tỷ lệ logged:", f"{100 * logged_rate:.2f}%")
print(
    "Wilson 95% của tỷ lệ log nếu giả định mẫu Bernoulli hợp lệ:",
    tuple(round(100 * v, 2) for v in ci_if_independent),
)
print("Tỷ lệ quần thể đã đối soát:", f"{100 * verified_rate:.2f}%")
print(
    "Chênh sai lệch logged - verified (pp):",
    round(100 * (logged_rate - verified_rate), 2),
)

assert logged_n == 1000
assert true_n == 2000
assert logged_rate == 0.8
assert verified_rate == 0.6
assert ci_if_independent[0] > verified_rate
~~~

**Cảnh báo diễn giải:** Kết quả `wilson_interval(800, 1000)` **không phải khoảng tin cậy hợp lệ cho tỷ lệ của toàn bộ 2.000 yêu cầu** trong tình huống này. Nó minh họa điều gì xảy ra nếu giả định sai 1.000 dòng là mẫu Bernoulli đại diện. Bản thân Wilson tốt hơn Wald ở một số tình huống không xử lý được **selection bias**.

### 14.2. Bảng giới hạn từ outcome chưa biết

~~~python
cohort_n = 1000
known_success = 600
known_failure = 300
unknown = 100

if known_success + known_failure + unknown != cohort_n:
    raise ValueError("Không đối soát được tổng cohort")

min_rate = known_success / cohort_n
max_rate = (known_success + unknown) / cohort_n

scenarios = pd.DataFrame({
    "unknown_success_rate": [0, 0.25, 0.50, 0.75, 1],
})
scenarios["estimated_total_rate"] = (
    known_success
    + unknown * scenarios["unknown_success_rate"]
) / cohort_n

print("Giới hạn thiếu outcome:", min_rate, max_rate)
print(scenarios.to_string(index=False))

assert min_rate == 0.60
assert max_rate == 0.70
assert abs(
    scenarios.loc[2, "estimated_total_rate"] - 0.65
) < 1e-12
~~~

Một dòng như `unknown_success_rate = 0.5` là **kịch bản giả định** chứ không phải ước lượng được xác nhận. Không gọi `min_rate, max_rate` là **95% confidence interval**.

### 14.3. Kiểm tra mất log khác nhau theo trạng thái và nhóm

~~~python
source_audit = pd.DataFrame({
    "outcome": ["success", "failure"],
    "reference_n": [1200, 800],
    "in_analysis_n": [800, 200],
})

source_audit["capture_rate"] = (
    source_audit["in_analysis_n"]
    / source_audit["reference_n"]
)
source_audit["omitted_n"] = (
    source_audit["reference_n"]
    - source_audit["in_analysis_n"]
)

assert (source_audit["omitted_n"] >= 0).all()
print(source_audit.to_string(index=False))
~~~

Bảng cho tỷ lệ coverage khoảng **66,67% ở nhóm thành công**, **25% ở nhóm không thành công**. Chính sự khác biệt ấy cảnh báo cơ chế dữ liệu **không giống chọn mẫu ngẫu nhiên không phụ thuộc outcome**.

Trong dữ liệu thật, cần kiểm tra cả thiết bị, phiên bản ứng dụng, kênh, ngày và tình trạng đủ cửa sổ quan sát. Đoạn mã không tự chứng minh nguồn tham chiếu đáng tin; chất lượng tham chiếu phải được xác minh bằng bằng chứng nghiệp vụ.

## 15. R: tính CI minh họa và giới hạn thiếu dữ liệu

Cùng các ví dụ độc lập ở trên có thể viết bằng **base R**, không cần package ngoài.

~~~r
wilson_interval <- function(successes, trials, z = 1.96) {
  stopifnot(
    length(successes) == 1L,
    length(trials) == 1L,
    is.finite(successes),
    is.finite(trials),
    successes >= 0,
    trials > 0,
    successes <= trials
  )

  p <- successes / trials
  denominator <- 1 + z^2 / trials
  center <- (p + z^2 / (2 * trials)) / denominator
  radius <- (
    z * sqrt(
      p * (1 - p) / trials
      + z^2 / (4 * trials^2)
    )
    / denominator
  )
  c(lower = center - radius, upper = center + radius)
}

logged_success <- 800
logged_n <- 1000
verified_success <- 1200
verified_n <- 2000

logged_rate <- logged_success / logged_n
verified_rate <- verified_success / verified_n

ci <- wilson_interval(logged_success, logged_n)
print(list(
  logged_rate = logged_rate,
  logged_ci_if_sampling_valid = ci,
  verified_rate = verified_rate,
  difference_pp = 100 * (logged_rate - verified_rate)
))

stopifnot(
  abs(logged_rate - 0.8) < 1e-12,
  abs(verified_rate - 0.6) < 1e-12,
  ci[1] > verified_rate
)

# Ví dụ khác: 1.000 request, 100 outcome chưa biết.
cohort_n <- 1000
known_success <- 600
known_failure <- 300
unknown <- 100
stopifnot(
  known_success + known_failure + unknown == cohort_n
)

bounds <- c(
  lower = known_success / cohort_n,
  upper = (known_success + unknown) / cohort_n
)

q <- c(0, 0.25, 0.50, 0.75, 1)
sensitivity <- data.frame(
  unknown_success_rate = q,
  total_rate = (known_success + unknown * q) / cohort_n
)

print(bounds)
print(sensitivity)
stopifnot(
  identical(unname(bounds), c(0.6, 0.7)),
  abs(sensitivity$total_rate[3] - 0.65) < 1e-12
)
~~~

**R hoặc Python có thể tính đúng phép toán trên một bảng sai.** Cả hai không tự xác minh coverage, quy tắc eligibility, thời gian chốt hoặc lỗi đo outcome. Trong báo cáo, nên trình bày hai loại đầu ra với nhãn tách biệt: **“CI dưới mô hình lấy mẫu”** và **“khoảng giới hạn do outcome chưa biết”**.

## 16. Ma trận phân loại: với mỗi dấu hiệu, nên sửa gì trước?

| Hiện tượng | Cơ chế nhiều khả năng cần kiểm tra | Hành động ưu tiên | Có nên chỉ tăng n? |
| --- | --- | --- | --- |
| CI rộng, nguồn đã được xác nhận đúng, đơn vị độc lập | Biến động lấy mẫu cao | Tính power và thu thêm đơn vị độc lập phù hợp | **Có thể** |
| CI hẹp, coverage khác rất lớn theo outcome | Selection/measurement bias | Sửa tracking, đối soát, đánh giá độ nhạy | **Không** |
| Có 1 triệu event từ rất ít user | SE giả định độc lập không hợp lệ | Xác định estimand, điều chỉnh theo cụm hoặc tổng hợp | **Không chỉ thêm event** |
| Nhóm B thiếu nhiều success log hơn A | Differential measurement error | Xác minh nguồn, sửa đo lường theo nhánh | **Không** |
| Nhiều khách còn chưa đủ 24 giờ | Cửa sổ trưởng thành không đúng | Đổi cohort/mốc chốt theo quy tắc nhất quán | **Không** |
| Tỷ lệ khác nhau sau JOIN nhiều–nhiều | Fanout và sai grain | Khôi phục một dòng trên đơn vị chuẩn | **Không** |
| Kết quả toàn bộ và phân khúc đảo chiều | Cơ cấu/estimand khác nhau; confounding có thể có | Xem composition, trọng số tham chiếu, thiết kế so sánh | Không tự giải quyết |
| Missing outcome không thể biết phân phối | Thiếu dữ liệu không nhận dạng được | Đặt bounds, điều tra nguồn, thu dữ liệu xác minh | Có thể thu **đúng loại dữ liệu thiếu** |
| Câu hỏi là dự báo kỳ tương lai từ dữ liệu một tuần | Chênh giữa quần thể đang có và quần thể tương lai | Backtesting, kiểm tra drift và tính đại diện kỳ | Chưa đủ nếu chỉ tăng event tuần cũ |
| Nguồn đầy đủ nhưng khảo sát chỉ mời khách hoạt động mạnh | Coverage/nonresponse bias | Thiết kế lại khung mời và xem trọng số | Không nếu vẫn mời cùng nhóm |

Bảng này là **gợi ý chẩn đoán**. Không thể kết luận một lỗi chỉ bằng một dấu hiệu: cần bằng chứng từ quy trình tạo dữ liệu và đối soát để xác định cơ chế.


## 17. Cách viết báo cáo: tách “chắc chắn thống kê” khỏi “chưa biết do thiết kế”

Một đoạn báo cáo gây hiểu lầm:

> “Conversion rate 80%, CI 95% = 77,52–82,48%, vì vậy chắc chắn đã vượt mục tiêu 70% và có thể triển khai.”

Trong ví dụ phần 5, câu này **không được phép suy ra** vì điều kiện chọn mẫu đại diện cho quần thể đã bị vi phạm. Một khoảng nhỏ có thể là **chắc chắn một cách sai chỗ**.

Mẫu báo cáo phù hợp hơn:

> “Trong **1.000 yêu cầu hiện diện ở bảng log**, tỷ lệ xác nhận đúng hạn là **80%**. Nếu giả định sai rằng các yêu cầu này tạo thành mẫu Bernoulli độc lập đại diện cho quần thể, khoảng Wald 95% minh họa là **77,52–82,48%**. Tuy nhiên, nguồn nghiệp vụ đối soát cho biết có **2.000 yêu cầu hợp lệ**, trong đó tổng cộng **1.200 yêu cầu xác nhận đúng hạn**, tức tỷ lệ cohort là **60%**. Bảng log chỉ bao phủ khoảng **66,67% yêu cầu thành công** và **25% yêu cầu không thành công**, nên khoảng tin cậy tính trên bảng log **không hợp lệ để suy luận về tỷ lệ toàn cohort**. Không nên quyết định mở rộng chiến dịch theo ngưỡng 70% từ dashboard trước khi sửa nguồn và xác nhận lại quy trình đo.”

Báo cáo này nêu tách biệt:

- **Con số quan sát:** 800/1.000 = 80% trong bảng log.
- **Khoảng thống kê giả định:** khoảng được tạo bởi công thức, nhưng **mô hình chọn mẫu không đúng đối tượng**.
- **Bằng chứng sai lệch thiết kế:** chênh giữa nguồn nghiệp vụ và bảng log, khác biệt coverage theo outcome.
- **Đại lượng đích đã xác minh trong tình huống giả định:** 1.200/2.000 = 60%.
- **Tác động quyết định:** ngưỡng 70% không đạt theo quần thể đã đối soát.
- **Hành động:** sửa hoặc đối soát pipeline trước khi sử dụng KPI vận hành.

### 17.1. Mẫu cấu trúc dùng cho một báo cáo thực

| Phần | Nội dung cần có |
| --- | --- |
| **Câu hỏi kinh doanh** | KPI dùng để quyết định điều gì và ngưỡng nào quan trọng? |
| **Estimand** | Quần thể, đơn vị, tử số/mẫu số, kỳ, eligibility, as-of |
| **Nguồn và coverage** | Hệ thống gốc, tỷ lệ được ghi, các nhóm mất dữ liệu |
| **Ước lượng quan sát** | Tử số, mẫu số, đơn vị, tỷ lệ/giá trị |
| **Statistical uncertainty** | SE/CI, phương pháp và giả định độc lập, sampling, trọng số |
| **Data-design uncertainty/bias** | Vấn đề đo, lựa chọn, thiếu, thời gian, nhãn, bản ghi trùng |
| **Độ nhạy** | Bounds, kịch bản, cơ sở chọn tham số, tác động lên ngưỡng |
| **Đối soát** | Nguồn tham chiếu, số chênh, phần chưa xác minh |
| **Khuyến nghị** | Có đủ cơ sở hành động chưa, cần sửa/thêm loại dữ liệu nào? |
| **Phiên bản** | Snapshot, thời điểm chốt, phiên bản mã, người kiểm tra |

Với người ra quyết định, có thể bắt đầu từ **ước lượng đích và giới hạn** thay vì hàng loạt thống kê. Với đồng nghiệp kiểm toán, cần đủ thông tin **tái lập tử số/mẫu số và cơ chế ghi nhận**.

### 17.2. Các câu nên và không nên dùng

| Nói thiếu chính xác | Diễn đạt có căn cứ |
| --- | --- |
| “Khoảng 95% nghĩa là xác suất KPI đúng là 95%.” | “Khoảng được xây theo phương pháp có mức bao phủ mục tiêu 95% dưới các giả định đã nêu.” |
| “Mẫu nhiều nên không thể bias.” | “Sai số lấy mẫu có thể nhỏ, nhưng coverage và đo lường vẫn phải kiểm chứng.” |
| “Có 100.000 event nên n = 100.000 user.” | “Có 100.000 event từ G user; phương sai phải phù hợp đơn vị và phụ thuộc.” |
| “100 khách thiếu chắc chắn thất bại.” | “Có 100 outcome chưa rõ, cần kiểm chứng hoặc nêu bounds/độ nhạy.” |
| “A/B randomize rồi, không cần QA tracking.” | “Randomization không bảo đảm outcome được đo đồng nhất giữa nhánh.” |
| “CI không chứa ngưỡng nên triển khai.” | “Chỉ xem xét ngưỡng sau khi xác nhận estimand, nguồn và giả định suy luận phù hợp.” |
| “Log là dữ liệu chuẩn tuyệt đối.” | “Nguồn tham chiếu có căn cứ nghiệp vụ; vẫn cần kiểm tra coverage và lineage.” |

## 18. Chọn hành động theo nguyên nhân, không theo hình thức biểu đồ

Có bốn hành động dễ bị lẫn:

**1. Thu thêm đơn vị độc lập** khi nguồn và thiết kế phù hợp, nhưng ước lượng còn quá biến động để phân biệt với ngưỡng quyết định. Nếu muốn tăng độ chính xác gấp đôi theo nghĩa **giảm SE một nửa** trong mô hình độc lập, thường phải thu khoảng **bốn lần** số đơn vị độc lập, giữ những điều kiện khác tương đương.

**2. Sửa thiết kế và pipeline** khi thiếu các nhóm, sai định nghĩa kết quả, lỗi JOIN hoặc sai thời gian. Việc thu thêm log từ cùng cơ chế lỗi có thể làm KPI sai trông ổn định hơn.

**3. Bổ sung nguồn đối soát hoặc xác minh mẫu bị thiếu** khi chưa rõ coverage, nonresponse hoặc MNAR. Ví dụ kiểm tra thủ công một mẫu ngẫu nhiên các request không có log, theo phương pháp chọn mẫu và quyền truy cập đã được xác nhận, có thể cung cấp bằng chứng thực tế hơn một giả định q tùy ý.

**4. Chọn phương pháp bất định đúng thiết kế** khi nhiều sự kiện trong người dùng, dữ liệu phân tầng, trọng số hoặc có tự tương quan. Điều chỉnh đúng SE có thể làm kết luận thận trọng hơn mà **không nhất thiết đổi ước lượng điểm**.

### 18.1. Khi nào tạm dừng quyết định?

Nên tạm hoãn kết luận vượt ngưỡng hoặc thay chính sách khi:

- Estimand còn mơ hồ, tử số/mẫu số chưa khớp định nghĩa nghiệp vụ.
- Chưa thể xác minh một sai lệch coverage lớn theo outcome hoặc treatment.
- Kết luận thay đổi chiều dưới những kịch bản thiếu dữ liệu còn hợp lý.
- Thử nghiệm có lỗi assignment hoặc outcome đo khác nhau giữa hai nhánh.
- Dữ liệu chưa đủ cửa sổ quan sát, hoặc lỗi thời gian làm nhiều cohort không so sánh được.
- Mức độ ảnh hưởng tiềm năng cao nhưng còn rất ít đơn vị độc lập hoặc ít cụm được lấy mẫu.

“Tạm dừng” không có nghĩa bỏ phân tích; đó là **một quyết định quản trị bằng chứng**: cần xác minh yếu tố nào trước khi cấp phép sử dụng kết quả.

## 19. Bài tập thực hành: CI hẹp có thay thế được kiểm tra coverage?

*Tình huống này độc lập với các ví dụ trước. Dữ liệu hoàn toàn giả định, không phải báo cáo của một doanh nghiệp thật.*

Một nhóm thương mại muốn biết **tỷ lệ yêu cầu thuê được xác nhận trong 24 giờ** có đạt **65%** hay không. Theo nguồn nghiệp vụ độc lập, cohort có **1.500 yêu cầu hợp lệ, trưởng thành**. Dashboard chỉ có **900 yêu cầu**, gồm **630 thành công** và **270 không thành công**. Có **600 yêu cầu bị bỏ sót** khỏi dashboard; ban đầu nhóm chưa biết outcome của 600 yêu cầu này.

Sau đó nhóm kiểm toán đối soát độc lập và xác minh trong 600 yêu cầu bị bỏ sót có **210 thành công** và **390 không thành công**. Giả sử các số nguồn nghiệp vụ và kiểm toán được xác nhận đúng trong phạm vi bài tập.

### Câu hỏi

1. Tính tỷ lệ thành công **trong 900 yêu cầu dashboard**.
2. Dưới giả định **không đúng** rằng 900 yêu cầu là mẫu Bernoulli độc lập đại diện cho quần thể, tính SE và khoảng Wald xấp xỉ 95%.
3. Khi **chưa biết outcome của 600 yêu cầu bị bỏ sót**, hãy tính **khoảng giới hạn logic** cho tỷ lệ của toàn bộ 1.500 yêu cầu.
4. So sánh kết luận đạt ngưỡng 65% từ dashboard với kết luận khi chỉ biết bounds. Có được xác nhận triển khai không?
5. Sau khi kiểm toán có thêm 210 thành công và 390 thất bại, tính **tỷ lệ đúng của cohort** và chênh lệch so với dashboard theo điểm phần trăm.
6. Tính **tỷ lệ được dashboard ghi nhận** ở nhóm thành công thực và nhóm không thành công thực. Cơ chế ghi nhận có vẻ đại diện không?
7. Nếu dashboard thu thêm 9.000 yêu cầu theo đúng cơ chế ghi nhận cũ, chỉ số sẽ đáng tin cho toàn cohort hơn một cách tự động không?
8. Giả sử một team khác có 400 event từ 40 user, mỗi người 10 event, với ICC giả định 0,1 và các điều kiện mô hình cụm đều. Tính DEFF và n hiệu dụng. Loại vấn đề này giống hay khác lỗi missing outcome của dashboard?
9. Viết **hai câu kết luận có trách nhiệm** gửi trưởng bộ phận.
10. Đề xuất ba kiểm tra/cải tiến để tránh lặp lại tình huống.

### Gợi ý tự đối chiếu

**Câu 1 — Tỷ lệ dashboard.**

\[
\hat p_{\mathrm{dashboard}}=\frac{630}{900}=\boxed{70\%}.
\]

**Câu 2 — SE và CI giả định.**

\[
SE_{\mathrm{naive}}=
\sqrt{\frac{0{,}70(0{,}30)}{900}}
=\sqrt{0{,}00023333\dots}
\approx0{,}01528.
\]

Biên dạng chuẩn 95%:

\[
1{,}96\times0{,}01528\approx0{,}02994.
\]

Vì vậy:

\[
CI_{\mathrm{naive}}\approx
[0{,}6701;\ 0{,}7299]
=\boxed{[67{,}01\%;72{,}99\%]}.
\]

Đây là **khoảng giả định sai mô hình chọn mẫu**, không được dùng như CI hợp lệ cho quần thể 1.500 yêu cầu.

**Câu 3 — Khoảng giới hạn trước kiểm toán.**

Nếu toàn bộ 600 yêu cầu thiếu đều thất bại, tử số chỉ có 630:

\[
p_{\min}=\frac{630}{1.500}=\boxed{42\%}.
\]

Nếu toàn bộ 600 đều thành công:

\[
p_{\max}=\frac{630+600}{1.500}
=\boxed{82\%}.
\]

Khoảng **[42%, 82%]** phản ánh **thiếu thông tin outcome**, không phải CI 95%.

**Câu 4 — Ngưỡng 65%.** Dashboard báo 70%, có vẻ vượt ngưỡng; nhưng [42%,82%] chứa cả giá trị dưới và trên 65%. **Chưa đủ căn cứ** khẳng định toàn cohort đạt ngưỡng nếu chưa xác minh outcome bị thiếu hoặc bổ sung giả định có cơ sở.

**Câu 5 — Sau kiểm toán.**

\[
p^*=\frac{630+210}{1.500}
=\frac{840}{1.500}=\boxed{56\%}.
\]

Chênh lệch dashboard − cohort là **70% − 56% = +14 điểm phần trăm**. Dashboard cho kết luận sai chiều so với ngưỡng 65%.

**Câu 6 — Mức độ được ghi nhận theo outcome thật.**

- Thành công thực: **840** yêu cầu, ghi nhận dashboard **630** ⇒ coverage \(630/840=\boxed{75\%}\).
- Không thành công thực: **270 + 390 = 660** yêu cầu, ghi nhận dashboard **270** ⇒ coverage \(270/660\approx\boxed{40{,}91\%}\).

Coverage **khác đáng kể theo outcome**. Bảng dashboard không phù hợp giả định được chọn ngẫu nhiên độc lập với kết quả.

**Câu 7 — Thu thêm 9.000 yêu cầu.** Không tự sửa lỗi; mẫu lớn theo cùng cơ chế chọn ưu tiên thành công có thể cho **CI hẹp hơn quanh tỷ lệ bị lệch**. Cần sửa cơ chế ghi nhận, kiểm toán và định nghĩa quần thể trước.

**Câu 8 — Phụ thuộc theo user.**

\[
DEFF=1+(10-1)\times0{,}1=\boxed{1{,}9},
\]

\[
n_{\mathrm{eff}}\approx\frac{400}{1{,}9}
\approx\boxed{210{,}53}.
\]

Đây là **vấn đề tính phương sai/độ bất định đúng cấu trúc cụm**, không nhất thiết là bias ước lượng điểm. Nó khác với việc bỏ sót outcome có hệ thống ở dashboard, và hai vấn đề có thể đồng thời xuất hiện.

**Câu 9 — Hai câu báo cáo.** “Dashboard ghi nhận 70% trên 900 yêu cầu nhưng thiếu 600 yêu cầu của cohort, vì vậy không thể dùng khoảng tin cậy lấy mẫu đơn giản để khẳng định KPI vượt 65%.” “Sau đối soát, tỷ lệ toàn bộ cohort là 56%; cần sửa coverage và phát hành lại báo cáo trước khi ra quyết định.”

**Câu 10 — Kiểm soát.** Ví dụ: (i) đối soát số request_id theo ngày và outcome giữa nguồn nghiệp vụ với dashboard, (ii) cảnh báo tỷ lệ thiếu theo kênh/thiết bị/trạng thái, (iii) khóa metric contract và thời điểm chốt; thêm kiểm tra JOIN fanout, nguồn tham chiếu và quy trình thông báo khi backfill làm thay đổi kết quả.

## 20. Checklist trước khi dùng CI để đưa ra khuyến nghị

- [ ] Đã nêu rõ câu hỏi kinh doanh, ngưỡng quyết định và đại lượng đích (estimand).
- [ ] Có quần thể, cohort, đơn vị, điều kiện đủ tư cách, tử số, mẫu số và mốc chốt.
- [ ] Phân biệt dữ liệu trong log với quần thể mà kết luận muốn suy rộng.
- [ ] Đã kiểm tra coverage bằng nguồn độc lập hoặc ghi rõ chưa thể xác minh.
- [ ] Đã kiểm tra trùng khóa, JOIN fanout, thay đổi nhãn và sai định nghĩa outcome.
- [ ] Kết quả chưa biết không bị tự động gán thất bại hoặc thành công.
- [ ] Có số lượng outcome đã biết và chưa biết, theo từng nhóm quan trọng.
- [ ] Có kiểm tra độ trưởng thành, timezone, event time và ingestion lag.
- [ ] Đã đánh giá thiếu dữ liệu theo thiết bị, cohort, nhóm A/B và phân khúc.
- [ ] Nếu dùng MCAR/MAR/MNAR, nêu giả định và điều gì chưa thể nhận dạng.
- [ ] CI có phương pháp, cỡ mẫu, mức tin cậy và điều kiện áp dụng rõ ràng.
- [ ] Không xem “CI 95%” là xác suất 95% KPI đúng hoặc dữ liệu đại diện.
- [ ] Nếu dữ liệu có lặp/cụm, phương sai phù hợp đơn vị và phụ thuộc.
- [ ] Nếu randomization theo user, không coi mọi event là độc lập.
- [ ] Nếu A/B, xác minh assignment, sample ratio, tracking và định nghĩa outcome đồng nhất.
- [ ] Có phân biệt CI do sampling với bounds/kịch bản do thiếu outcome.
- [ ] Không gọi một khoảng độ nhạy giả định là khoảng tin cậy 95%.
- [ ] Nếu dùng trọng số, nêu quần thể tham chiếu, cơ sở trọng số và điều kiện áp dụng.
- [ ] Có phân tích kết luận còn đúng không dưới các kịch bản dữ liệu còn hợp lý.
- [ ] Kết luận tách **ước lượng quan sát**, **độ bất định thống kê** và **rủi ro sai lệch thiết kế**.
- [ ] Đã đối chiếu tác động của sai lệch với ngưỡng quyết định kinh doanh.
- [ ] Khi chứng cứ chưa đủ, không trình bày con số với độ chắc chắn giả.
- [ ] Có người chịu trách nhiệm sửa nguồn, kiểm toán, cập nhật và phát hành lại KPI.
- [ ] Chỉ chia sẻ dữ liệu và đầu ra trong phạm vi được phép, không tiết lộ định danh không cần thiết.
- [ ] Đã ghi snapshot, mốc as-of, phiên bản mã, giới hạn và bước xác minh tiếp theo.

**Ghi nhớ:** **Statistical uncertainty** trả lời câu hỏi “ước lượng này dao động bao nhiêu dưới những giả định thống kê và thiết kế lấy mẫu nào?”. **Sai lệch do thiết kế dữ liệu** hỏi “dữ liệu và phương pháp đang đo có đúng quần thể, đơn vị và kết quả kinh doanh mà ta tuyên bố không?”. Một **khoảng tin cậy hẹp** không loại trừ **bias lớn**. Trong DATA_ANALYTICS, hãy xác nhận estimand và nguồn, kiểm tra chất lượng, tính bất định phù hợp, phân tích độ nhạy rồi mới khuyến nghị hành động.
