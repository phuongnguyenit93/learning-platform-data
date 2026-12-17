# Phân biệt ngoại lệ nghiệp vụ với lỗi dữ liệu

Trong **Data Analytics**, một giá trị khác thường không đồng nghĩa với một giá trị sai. Một đơn hàng có giá trị gấp 20 lần thông thường có thể là giao dịch bán sỉ hợp lệ; một giao dịch có số tiền âm có thể là khoản hoàn tiền đúng quy trình. Ngược lại, số lượng đơn hàng “trông bình thường” vẫn có thể bị đếm hai lần do hệ thống gửi trùng sự kiện.

Nếu người phân tích tự động xóa mọi giá trị ngoại lai, kết quả khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo có thể bị sai lệch. Nếu giữ mọi giá trị mà không kiểm tra, báo cáo cũng có thể chứa dữ liệu hỏng. Vì thế, trước khi làm sạch dữ liệu bằng **Python hoặc R**, cần phân biệt **điều hiếm gặp nhưng có thật trong nghiệp vụ** với **điều vi phạm tính đúng đắn của dữ liệu**.

Bài học thuộc chương **Chất lượng dữ liệu** này hướng dẫn nhận diện, xác minh, phân loại và xử lý hai loại tình huống để đưa ra khuyến nghị kinh doanh có căn cứ.

> **Lưu ý về ví dụ:** Mọi đơn hàng, mã sự kiện, mức tiền và quy tắc minh họa dưới đây đều là **giả định học tập**. Quy tắc nghiệp vụ và ngưỡng phát hiện trong một hệ thống thật phải được xác nhận với người sở hữu dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **ngoại lệ nghiệp vụ**, **lỗi dữ liệu** và **trường hợp chưa đủ bằng chứng để kết luận**.
2. Xây dựng các quy tắc kiểm tra tính hợp lệ dựa trên **ngữ nghĩa chỉ số, hạt dữ liệu, khóa, thời gian và quy trình nghiệp vụ**.
3. Dùng phương pháp thống kê để **phát hiện ứng viên bất thường**, không đánh đồng phát hiện ngoại lai với kết luận dữ liệu sai.
4. Đối chiếu sự kiện khác thường với nguồn có thẩm quyền, nhật ký hệ thống và xác nhận nghiệp vụ.
5. Chọn cách xử lý phù hợp: giữ nguyên, đánh dấu, chuẩn hóa, sửa theo nguồn, khử trùng, cách ly hoặc tạm hoãn công bố.
6. Trình bày tác động của cách xử lý ngoại lệ đến KPI và đề xuất hành động có thể kiểm chứng.

## 2. Những khái niệm cần tách bạch

**Ngoại lệ nghiệp vụ (business exception)** là một sự kiện hoặc trạng thái **có thật, hợp lệ theo quy trình**, nhưng khác mẫu hình thường gặp. Ví dụ: đơn hàng số tiền bằng 0 do chương trình tặng sản phẩm đã được phê duyệt; giao dịch hoàn tiền âm; đơn hàng lớn vào kỳ khuyến mại; chi phí vận chuyển đột biến vì đơn giao vùng xa.

**Lỗi dữ liệu (data error)** là bản ghi, cách đo hoặc quá trình xử lý **không phản ánh đúng sự kiện cần đo hoặc vi phạm hợp đồng dữ liệu**. Ví dụ: cùng một sự kiện bị nạp hai lần, sai đơn vị tiền tệ, ngày giao dịch bất khả thi, trường bắt buộc bị mất, hoặc mã trạng thái không tồn tại trong danh mục hợp lệ.

**Bất thường thống kê (statistical anomaly/outlier)** chỉ là quan sát hiếm so với một phân phối hay đường nền cụ thể. Nó là **tín hiệu để kiểm tra**, chưa phải nhãn “đúng” hay “sai”.

**Bất thường kinh doanh cần xử lý (business incident)** là sự kiện có thật nhưng có thể gây tổn thất: tỷ lệ thất bại thanh toán tăng, gian lận, lỗi vận hành hoặc nhu cầu vượt công suất. Dữ liệu ghi nhận những sự kiện này có thể hoàn toàn chính xác; chính hoạt động kinh doanh mới là điều cần xử lý.

| Tình huống | Ví dụ | Dữ liệu có đúng không? | Hướng xử lý ban đầu |
| --- | --- | --- | --- |
| Bình thường, hợp lệ | Đơn mua hàng 120.000 VND đúng quy trình. | Có căn cứ là đúng. | Giữ và dùng theo định nghĩa chỉ số. |
| Ngoại lệ nghiệp vụ đã xác minh | Đơn 0 VND thuộc chương trình tặng đã phê duyệt. | Có, dù hiếm. | Giữ; gắn nhãn chương trình nếu cần phân tích riêng. |
| Lỗi dữ liệu đã xác minh | Sự kiện thanh toán được gửi trùng cùng một ID và cùng payload. | Không đúng ở hạt “một sự kiện”. | Khử bản sao theo khóa và quy tắc rõ ràng, lưu dấu vết. |
| Chưa xác định | Đơn 5.000.000 VND từ kênh thường, chưa có chứng từ đối chiếu. | **Chưa biết.** | Gắn cờ kiểm tra; tránh tự sửa/xóa. |
| Sự cố nghiệp vụ có thật | Khách không thanh toán được do cổng thanh toán lỗi. | Log lỗi có thể đúng. | Giữ dữ liệu; điều tra, khắc phục vận hành. |

**Một bản ghi có thể vừa bất thường về nghiệp vụ, vừa chứa lỗi dữ liệu.** Ví dụ một đơn bán sỉ giá trị cao là có thật nhưng lại bị nhân đôi khi đồng bộ. Cần giữ **sự kiện thật** và sửa **phần nhân đôi**, không chọn một nhãn duy nhất cho cả hai vấn đề.

## 3. Bắt đầu từ định nghĩa của dữ liệu, không bắt đầu từ ngưỡng ngoại lai

Trước khi đánh giá một giá trị có “sai” hay không, hãy hỏi **bản ghi đang đại diện cho điều gì** và **phép đo có cho phép giá trị ấy không**.

### 3.1. Xác định hạt dữ liệu và khóa

**Hạt dữ liệu (grain)** là đơn vị mà mỗi dòng đại diện:

- **Một đơn hàng trạng thái hiện tại:** khóa có thể là **order_id**.
- **Một dòng hàng trong đơn:** khóa có thể là **(order_id, line_item_id)**.
- **Một sự kiện giao dịch:** khóa có thể là **event_id**; nhiều sự kiện có thể liên quan cùng một đơn.
- **Một phiên bản trạng thái đơn:** khóa có thể là **(order_id, version)**.
- **Một bản chụp hàng tồn theo ngày:** khóa có thể là **(date, sku_id, warehouse_id)**.

Hai bản ghi có cùng **order_id** chưa chắc là trùng sai: một đơn có thể có sự kiện mua, hoàn tiền, hủy hoặc cập nhật trạng thái. Ngược lại, hai dòng có **event_id** giống hệt nhau có thể là cùng sự kiện bị nạp lặp. Kiểm tra trùng khóa khi chưa định nghĩa grain có nguy cơ xóa dữ liệu hợp lệ.

### 3.2. Hiểu ngữ nghĩa và đơn vị của từng cột

Một giá trị **−120.000 VND** hợp lệ nếu cột **amount_vnd** biểu diễn **dòng tiền có dấu** và sự kiện là **refund**. Nó có thể vi phạm quy tắc nếu cùng trường được dùng cho **giá trị bán hàng gốc của sự kiện sale** và miền giá trị của sale phải không âm.

Tương tự:

- **0 VND:** có thể là quà tặng đã duyệt, phiếu giảm giá toàn phần, hoặc sự kiện tính tiền bị lỗi.
- **1.000.000:** có thể là VND hoặc đơn vị nhỏ của tiền tệ khác; không thể xác định lỗi chỉ nhìn số.
- **Thời gian ngoài giờ làm:** có thể hợp lệ đối với giao dịch trực tuyến, nhưng đáng ngờ nếu nguồn được định nghĩa là giao dịch tại quầy chỉ mở giờ hành chính.
- **Ngày sự kiện trước ngày ghi nhận:** thường bình thường khi có độ trễ đồng bộ; **ngày sự kiện nằm trong tương lai** cần xác minh múi giờ, đồng hồ thiết bị và quy tắc xử lý.
- **Trường null:** sai nếu là trường bắt buộc theo hợp đồng; có thể hợp lệ nếu không áp dụng cho loại sự kiện đó.

Vì vậy, một quy tắc chất lượng dữ liệu phải có điều kiện **theo loại sự kiện, trạng thái, nguồn và thời điểm hiệu lực**, thay vì dùng một giới hạn đơn giản cho mọi dòng.

### 3.3. Phân biệt ba nhóm quy tắc

| Nhóm quy tắc | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Hợp đồng kỹ thuật** | Schema, định dạng, khóa, kiểu dữ liệu, phạm vi có đúng? | ID sự kiện không rỗng; thời gian phân tích được; số tiền là số và dùng VND. |
| **Bất biến nghiệp vụ** | Một trạng thái có phù hợp quy trình đã được xác nhận? | **Sale** không có tiền âm; **refund** được ghi âm và tham chiếu giao dịch hợp lệ theo quy tắc giả định. |
| **Tín hiệu thống kê** | Giá trị có quá khác mức thông thường theo phân khúc và thời gian? | Đơn web thường ngày vượt 2.000.000 VND nên kiểm tra, nhưng chưa tự coi là sai. |

Vi phạm **hợp đồng kỹ thuật** hoặc **bất biến nghiệp vụ đã xác minh** là dấu hiệu mạnh để cách ly hoặc sửa lỗi. Vượt **ngưỡng thống kê** chỉ tạo **ứng viên cần xem xét**. Không lấy ngưỡng thống kê thay cho quy tắc nghiệp vụ.

## 4. Quy trình phân loại ngoại lệ trong thực tế

### Bước 1 — Ghi nhận tín hiệu cùng bối cảnh

Đừng chỉ lưu “amount = 5.000.000”. Cần có **định danh bản ghi, nguồn, đơn vị, kiểu giao dịch, thời gian sự kiện, thời gian nạp, phiên bản dữ liệu, kênh, chương trình, trạng thái, người tạo và phép kiểm tra bị kích hoạt**.

Ví dụ câu hỏi điều tra tốt: *“Sự kiện sale E09 giá trị 5.000.000 VND thuộc kênh web thường, cao hơn ngưỡng rà soát của nhóm này; hệ thống đơn hàng và thanh toán có cùng giá trị không, có phải đơn doanh nghiệp hay đổi đơn vị tính không?”*

### Bước 2 — Loại trừ lỗi kỹ thuật cơ bản

Kiểm tra lần lượt:

1. Schema có đổi trường hay đổi đơn vị (VND, nghìn VND, phần nhỏ tiền tệ) không?
2. Có lỗi parse số, dấu âm, dấu phân cách thập phân hoặc múi giờ không?
3. Có bản ghi trùng khi API retry, sự kiện gửi lại hoặc join nhiều-nhiều không?
4. Dữ liệu của kỳ đã chốt chưa, có sự kiện đến muộn hoặc cập nhật bị bỏ sót không?
5. Khóa và hạt dữ liệu có khớp phép đo KPI không?

Nếu lỗi đến từ phép nối, có thể một đơn thật bị nhân thành nhiều dòng chỉ vì nối bảng **orders** với bảng **order_items** nhưng lại tính tổng tiền đơn trên từng dòng hàng. Sửa phép nối và grain là cách xử lý đúng; tự xóa những “đơn cao” ở cuối báo cáo không chữa được nguyên nhân.

### Bước 3 — Đối chiếu bằng chứng nghiệp vụ

Tra cứu nguồn có thẩm quyền phù hợp: giao dịch thanh toán đã quyết toán, hóa đơn, yêu cầu hoàn tiền, chương trình khuyến mại đã duyệt, nhật ký vận hành, log phát hành hoặc xác nhận của bộ phận phụ trách. Cần xem bằng chứng ứng với **cùng order_id, event_id, phiên bản và thời điểm**.

Ví dụ **đơn bán sỉ 2.400.000 VND** vượt mức mua lẻ thường thấy nhưng có phiếu bán sỉ và giao dịch khớp thì nên phân loại **ngoại lệ hợp lệ**, không sửa xuống 240.000 VND chỉ để “gần trung bình”.

### Bước 4 — Ghi quyết định và cách xử lý

| Kết luận | Điều kiện có thể dùng | Hành động có kiểm soát |
| --- | --- | --- |
| **Bình thường** | Qua mọi kiểm tra cần thiết, không có tín hiệu nghiệp vụ đáng ngờ. | Giữ nguyên, cập nhật thống kê. |
| **Ngoại lệ nghiệp vụ hợp lệ** | Có bằng chứng đáng tin về một tình huống hiếm nhưng được phép. | Giữ giá trị; gắn nhãn phân khúc/sự kiện; đánh giá tác động đến KPI. |
| **Lỗi dữ liệu có thể sửa** | Có nguồn chuẩn và quy tắc sửa được phê duyệt. | Sửa ở pipeline hoặc tạo bản chuẩn hóa, giữ bản thô và log thay đổi. |
| **Lỗi/xung đột chưa thể sửa** | Sai khóa, sai quy tắc hoặc không xác định giá trị thật. | Cách ly, giao người xử lý; không tự điền giá trị tưởng tượng. |
| **Chưa xác định** | Giá trị đáng ngờ nhưng chưa có bằng chứng để khẳng định đúng/sai. | Đặt trạng thái review, chỉ dùng theo chính sách dữ liệu tạm thời đã công bố. |
| **Sự cố nghiệp vụ đã xác minh** | Dữ liệu đúng nhưng phản ánh sự cố thật. | Giữ dữ liệu, chuyển cảnh báo đến bộ phận vận hành và đo hiệu quả khắc phục. |

Lưu **người ra quyết định, bằng chứng, ngày phê duyệt, quy tắc áp dụng, lý do và phiên bản dữ liệu**. Kết quả phân loại có thể thay đổi sau khi nhận chứng từ bổ sung, nên cần khả năng truy vết và tính lại chỉ số.

## 5. Phát hiện bất thường thống kê mà không tự động xóa dữ liệu

Khám phá dữ liệu có thể dùng biểu đồ phân phối, boxplot, số đếm theo thời gian, **IQR**, **MAD**, z-score hoặc mô hình phát hiện bất thường. Nhưng hiệu quả phụ thuộc loại biến và bối cảnh.

### 5.1. IQR và MAD chỉ xác định độ khác thường

Với các phân vị thứ nhất **Q1** và thứ ba **Q3**, đặt **IQR = Q3 − Q1**. Một quy tắc khám phá phổ biến gắn cờ giá trị ngoài khoảng:

\[
[Q1-1{,}5\times IQR,\; Q3+1{,}5\times IQR].
\]

Đây là **quy tắc gợi ý ứng viên ngoại lai**, không phải định nghĩa lỗi dữ liệu hoặc giới hạn áp dụng bắt buộc. Với phân phối lệch phải như giá trị đơn hàng, nhiều đơn lớn hợp lệ có thể nằm ngoài ranh giới này.

**MAD** (median absolute deviation) là trung vị của khoảng cách tuyệt đối tới trung vị:

\[
\mathrm{MAD}=\operatorname{median}(|x_i-\operatorname{median}(x)|).
\]

MAD và trung vị ít bị kéo lệch bởi một số giá trị cực lớn hơn trung bình và độ lệch chuẩn thông thường. Tuy nhiên, các ngưỡng dựa trên MAD cũng **không xác minh ngữ nghĩa** của từng sự kiện.

### 5.2. Chia theo phân khúc trước khi đánh giá

Một giao dịch 2.400.000 VND có thể rất lạ trong **khách lẻ** nhưng bình thường trong **khách doanh nghiệp**. Tỷ lệ hủy trong ngày lễ có thể khác ngày thường; số đơn ban đêm có thể khác giờ cao điểm.

Khi cần, hãy phân tích theo **kênh, loại khách, sản phẩm, khu vực, mùa vụ hoặc trạng thái giao dịch**, với điều kiện số mẫu đủ và các định nghĩa nhất quán. Nếu tạo quá nhiều phân khúc nhỏ, ngưỡng sẽ kém ổn định và số cảnh báo giả tăng.

### 5.3. Độ lớn ảnh hưởng không đồng nghĩa độ sai

Một giao dịch lớn có thể chi phối doanh thu ngày dù hoàn toàn hợp lệ; một sự kiện trùng nhỏ có thể ít ảnh hưởng đến tổng tiền nhưng làm sai tỷ lệ chuyển đổi hoặc số khách. Ưu tiên kiểm tra dựa trên **mức nghi ngờ, thiệt hại có thể gây ra, tần suất và khả năng xác minh**, không chỉ nhìn mức độ xa trung bình.

Đặc biệt, đừng loại các sự kiện thật là biểu hiện của sự cố kinh doanh: nếu tỷ lệ lỗi thanh toán tăng mạnh sau phát hành, xóa “ngoại lệ” sẽ làm mất đúng tín hiệu mà doanh nghiệp cần phát hiện.

## 6. Tình huống thực hành: giao dịch 0 VND, hoàn tiền âm và sự kiện trùng

Giả sử một nền tảng giao dịch lưu sự kiện tài chính có các trường:

- **event_id:** định danh **duy nhất cho mỗi sự kiện**. Bản gửi lại cùng ID và cùng nội dung là bản sao nạp lặp.
- **order_id:** định danh đơn hàng; **một đơn có thể có sự kiện sale và refund** riêng.
- **event_type:** **sale** (ghi nhận giao dịch bán) hoặc **refund** (hoàn tiền).
- **amount_vnd:** số tiền có dấu theo đơn vị VND, dùng để minh họa **tổng dòng tiền có dấu**. Quy tắc giả định: **sale không âm** và **refund âm** nếu có hoàn tiền.
- **promo_approved, bulk_verified, refund_approved:** dấu xác nhận nghiệp vụ được đối chiếu từ nguồn có thẩm quyền.
- **channel:** kênh của giao dịch, ví dụ **web** hoặc **bulk_b2b**.

Quy tắc bổ sung của ví dụ: **sale bằng 0 VND** chỉ được phân loại là **ngoại lệ hợp lệ** khi chương trình tặng hàng đã được phê duyệt. Sale bằng 0 nhưng **chưa có phê duyệt** cần xác minh, không tự động kết luận lỗi. Sale hơn **2.000.000 VND** ngoài kênh bán sỉ đã xác minh được đưa vào hàng đợi rà soát; đây **không** phải ranh giới hợp lệ/sai của dữ liệu.

### 6.1. Dữ liệu giả định

| Dòng | event_id | order_id | Loại | Số tiền (VND) | Bối cảnh | Nhận định ban đầu |
| ---: | --- | --- | --- | ---: | --- | --- |
| 1 | E01 | O01 | sale | 100.000 | Web thường | Bình thường |
| 2 | E02 | O02 | sale | 120.000 | Web thường | Bình thường |
| 3 | E03 | O03 | sale | 0 | Chương trình tặng đã duyệt | Ngoại lệ hợp lệ |
| 4 | E04 | O04 | sale | 2.400.000 | Đơn bán sỉ đã xác minh | Ngoại lệ hợp lệ |
| 5 | E05 | O02 | refund | −120.000 | Hoàn tiền đã phê duyệt cho O02 | Ngoại lệ hợp lệ |
| 6 | E06 | O05 | sale | −50.000 | Sai quy tắc số tiền của sale | Lỗi dữ liệu cần cách ly |
| 7 | E07 | O06 | sale | 95.000 | Web thường | Bình thường |
| 8 | E07 | O06 | sale | 95.000 | Bản sao cùng ID và nội dung dòng 7 | Bản sao nạp lặp |
| 9 | E08 | O07 | sale | 0 | Chưa thấy phê duyệt chương trình | Cần xác minh |
| 10 | E09 | O08 | sale | 5.000.000 | Web thường; chưa có chứng từ đối chiếu | Cần xác minh |

Ba điểm quan trọng:

1. **E03 và E08 đều bằng 0 VND** nhưng bằng chứng nghiệp vụ khác nhau. Không nên gộp vào một quy tắc “0 là lỗi” hoặc “0 luôn hợp lệ”.
2. **E02 và E05 cùng order_id O02** nhưng là hai sự kiện khác nhau; đây là giao dịch bán và hoàn tiền hợp lệ. **Dòng 7 và 8 cùng event_id E07** mới là bản sao do nạp lặp trong tình huống này.
3. **E04 lớn nhưng đã được chứng thực**, còn **E09 lớn hơn và chưa được xác minh**. Ngưỡng 2.000.000 VND giúp ưu tiên xem xét, không tự cho phép xóa E09.

### 6.2. Tác động của xử lý sai

Nếu cộng tất cả 10 dòng thô theo quy ước tiền có dấu của ví dụ:

\[
\text{Tổng thô}
=100.000+120.000+0+2.400.000-120.000-50.000
+95.000+95.000+0+5.000.000
=7.640.000\text{ VND}.
\]

Nếu chỉ tính các **sự kiện đã được xác nhận là hợp lệ** và loại bản sao E07 thứ hai, tạm giữ E06/E08/E09 ngoài chỉ số chưa được chốt, tổng của các dòng **E01, E02, E03, E04, E05, E07** là:

\[
100.000+120.000+0+2.400.000-120.000+95.000
=2.595.000\text{ VND}.
\]

**2.595.000 VND chỉ là tổng trên tập đã xác minh**, **không** phải doanh thu chính thức hoặc kết luận rằng 5.045.000 VND còn lại là tiền sai. E09 có thể là đơn thật trị giá 5.000.000 VND; trước khi có chứng từ, phạm vi tính toán chỉ mới **tạm thời**. Trong hệ thống thật, còn phải áp dụng chính sách ghi nhận doanh thu, phí, thuế, thời điểm quyết toán và quy tắc hủy/hoàn.

Nếu tự xóa mọi đơn có giá trị vượt **2.000.000 VND**, ta sẽ xóa luôn **E04 — đơn bán sỉ đã được xác minh**. Nếu tự xóa mọi số tiền âm, ta làm mất khoản hoàn tiền **E05**, khiến tổng dòng tiền bị thổi phồng. Nếu giữ cả hai E07, tổng tiền bị cộng thêm **95.000 VND** không có sự kiện mới tương ứng.

## 7. Thực hành Python: phân loại có giải thích và giữ bằng chứng

Đoạn mã sử dụng **dữ liệu giả định nêu trên**, cần thư viện **pandas**. Nó phân loại mỗi dòng theo quy tắc đã công bố, phát hiện bản sao của **event_id** và **không tự động xóa** các ứng viên chưa xác minh. Các cột phê duyệt trong ví dụ được giả định đã đối chiếu với nguồn nghiệp vụ; ở môi trường thật cần tích hợp nguồn và lưu chứng từ.

~~~python
import pandas as pd


def event(event_id, order_id, kind, amount, channel="web",
          promo_approved=False, bulk_verified=False,
          refund_approved=False):
    return {
        "event_id": event_id,
        "order_id": order_id,
        "event_type": kind,
        "amount_vnd": amount,
        "channel": channel,
        "promo_approved": promo_approved,
        "bulk_verified": bulk_verified,
        "refund_approved": refund_approved,
    }


e07 = event("E07", "O06", "sale", 95000)
rows = [
    event("E01", "O01", "sale", 100000),
    event("E02", "O02", "sale", 120000),
    event("E03", "O03", "sale", 0, promo_approved=True),
    event("E04", "O04", "sale", 2400000,
          channel="bulk_b2b", bulk_verified=True),
    event("E05", "O02", "refund", -120000,
          refund_approved=True),
    event("E06", "O05", "sale", -50000),
    e07,
    e07.copy(),  # Bản sao nạp lại cùng event_id và payload.
    event("E08", "O07", "sale", 0),
    event("E09", "O08", "sale", 5000000),
]
df = pd.DataFrame(rows)

# Kiểm tra kỹ thuật cơ bản.
assert df["event_id"].notna().all()
assert df["order_id"].notna().all()
assert df["amount_vnd"].notna().all()

# Một event_id có nhiều payload khác nhau là xung đột phải điều tra.
payload_cols = [c for c in df.columns if c != "event_id"]
conflict = (
    df.groupby("event_id")[payload_cols]
    .nunique(dropna=False)
    .gt(1)
    .any(axis=1)
)
assert not conflict.any(), "Cung event_id nhung payload mau thuan"

df["is_replayed"] = df.duplicated("event_id", keep="first")


def classify(row):
    if row["is_replayed"]:
        return "ban_sao_nap_lai"
    if row["event_type"] not in ("sale", "refund"):
        return "can_xac_minh"
    if row["event_type"] == "sale" and row["amount_vnd"] < 0:
        return "loi_du_lieu"
    if row["event_type"] == "refund" and row["amount_vnd"] >= 0:
        return "loi_du_lieu"
    if row["event_type"] == "sale" and row["amount_vnd"] == 0:
        return (
            "ngoai_le_da_xac_minh"
            if row["promo_approved"] else "can_xac_minh"
        )
    if row["event_type"] == "refund":
        return (
            "ngoai_le_da_xac_minh"
            if row["refund_approved"] else "can_xac_minh"
        )
    if row["amount_vnd"] > 2000000:
        return (
            "ngoai_le_da_xac_minh"
            if row["channel"] == "bulk_b2b" and row["bulk_verified"]
            else "can_xac_minh"
        )
    return "binh_thuong"


df["phan_loai"] = df.apply(classify, axis=1)
counts = df["phan_loai"].value_counts().to_dict()
print(counts)
assert counts == {
    "binh_thuong": 3,
    "ngoai_le_da_xac_minh": 3,
    "can_xac_minh": 2,
    "loi_du_lieu": 1,
    "ban_sao_nap_lai": 1,
}

raw_signed_total = int(df["amount_vnd"].sum())
accepted_types = {"binh_thuong", "ngoai_le_da_xac_minh"}
verified_total = int(
    df.loc[df["phan_loai"].isin(accepted_types), "amount_vnd"].sum()
)

print(f"Tong tho: {raw_signed_total:,} VND")
print(f"Tong da xac minh: {verified_total:,} VND")
assert raw_signed_total == 7640000
assert verified_total == 2595000
~~~

Ở ví dụ này, **ba dòng bình thường**, **ba dòng ngoại lệ hợp lệ**, **hai dòng chờ xác minh**, **một dòng lỗi quy tắc** và **một bản sao nạp lại** được phân loại riêng. Mã kiểm tra rằng các dòng có cùng event_id mang **payload nhất quán** trước khi coi lần xuất hiện thứ hai là bản sao; nếu payload mâu thuẫn phải dừng quy trình xác minh, không tùy tiện lấy bản đầu hoặc bản cuối.

**Giới hạn của ví dụ:** mã chỉ mô tả quy tắc phân loại trên bảng nhỏ đã có cờ xác nhận nghiệp vụ; chưa thay thế hệ thống kiểm toán, xác nhận chứng từ, xử lý cập nhật đồng thời hay đối soát dữ liệu nguồn. Trong pipeline thật, cần lưu **bản thô**, **bản chuẩn hóa**, **trạng thái xác minh** và **lịch sử quyết định**, không ghi đè dữ liệu gốc.

## 8. Xử lý ngoại lệ theo mục đích phân tích

Cùng một sự kiện có thể được xử lý khác nhau tùy **đại lượng cần ước lượng**, nhưng mọi khác biệt phải minh bạch.

| Mục đích | Dữ liệu nào cần giữ? | Rủi ro khi xử lý sai |
| --- | --- | --- |
| **Tổng dòng tiền có dấu** | Sale và refund hợp lệ; khử bản sao sự kiện, xử lý trường chờ xác minh theo chính sách. | Xóa refund làm phóng đại tổng tiền; giữ trùng làm đếm đôi. |
| **Số đơn hàng mới** | Dữ liệu ở hạt **một đơn** theo định nghĩa đơn đủ điều kiện. | Đếm sale và refund cùng order_id thành hai đơn. |
| **Tỷ lệ chuyển đổi** | Đếm lượt/người dùng đủ điều kiện và chuyển đổi theo định nghĩa nhất quán. | Sự kiện trùng làm tăng tử số hoặc thay đổi mẫu số không tương thích. |
| **Giá trị đơn hàng điển hình** | Có thể báo cáo trung vị/phân vị, phân khúc khách lẻ và bán sỉ. | Xóa mọi đơn lớn thật làm mất phân khúc giá trị cao. |
| **Phân tích thử nghiệm A/B** | Dùng cùng quy tắc đo và xử lý lỗi cho hai nhánh; xem tỷ lệ dữ liệu bị cách ly theo nhánh. | Thiếu dữ liệu không đều giữa các nhánh tạo chênh lệch giả. |
| **Dự báo nhu cầu** | Giữ các biến cố thật và gắn cờ chiến dịch, lễ, gián đoạn; sửa lỗi ghi nhận đã xác minh. | Xóa đỉnh nhu cầu thật khiến mô hình đánh giá thấp nhu cầu tương lai. |

Với ngoại lệ đã xác minh, nên giữ **biến chỉ báo** như **is_promotion**, **is_bulk_order**, **is_refund**, **incident_period** khi phù hợp. Người học có thể so sánh kết quả **bao gồm** và **không bao gồm** từng loại ngoại lệ như một phép phân tích độ nhạy, nhưng phải ghi rõ mỗi ước lượng trả lời câu hỏi gì.

Nếu việc thiếu hoặc sai dữ liệu tập trung ở nhóm nào đó — ví dụ chỉ các lượt thanh toán trên Android hoặc một nhánh A/B test — loại bỏ phần lỗi có thể tạo **thiên lệch chọn mẫu**. Khi ấy chỉ kiểm tra tổng số dòng sạch là chưa đủ; cần đánh giá **tỷ lệ lỗi theo nhóm và thời gian**.

## 9. Khi nào sửa, khi nào loại, khi nào chặn xuất bản?

Nguyên tắc là chọn biện pháp **ít phá hủy bằng chứng** nhất mà vẫn giữ được tính đúng đắn của chỉ số.

### 9.1. Giữ nguyên và gắn cờ

Áp dụng với **ngoại lệ nghiệp vụ thật** và các bất thường cần phục vụ phân tích. Ví dụ, đơn bán sỉ được xác minh vẫn có thể cần xuất hiện trong báo cáo doanh thu toàn doanh nghiệp, đồng thời được tách riêng khi mô tả hành vi mua lẻ.

### 9.2. Chuẩn hóa hoặc sửa từ nguồn có thẩm quyền

Nếu API trả số tiền theo **đơn vị nhỏ nhất của tiền tệ** mà bản phân tích tưởng là VND, hãy sửa phép chuyển đổi đơn vị theo schema nguồn và có kiểm tra, thay vì “giảm giá trị lớn xuống 100 lần” theo cảm tính. Nếu sai do join, sửa phép nối và grain. Nếu sai do múi giờ, chuyển đổi theo quy tắc thời gian được phê duyệt.

Mỗi bản sửa nên có **giá trị trước/sau, nguyên nhân, tham chiếu bằng chứng và phiên bản quy tắc**.

### 9.3. Khử trùng có khóa xác định

Khi cùng một sự kiện thực sự được nạp hai lần, xử lý bằng khóa idempotent và kiểm tra payload; phân biệt bản sao với bản cập nhật hợp lệ. Đừng khử mọi dòng có cùng số tiền hoặc cùng khách hàng.

### 9.4. Cách ly và chờ xác minh

Nếu số tiền vi phạm hợp đồng mà không có nguồn để sửa, hoặc nếu dữ liệu có xung đột nghiêm trọng, hãy đưa vào **quarantine/review**. Có thể duy trì báo cáo trên tập đã xác minh **với nhãn “chưa hoàn chỉnh”** nếu chính sách kinh doanh cho phép; không công bố con số như thể toàn bộ giao dịch đã được đối soát.

Đặt ngưỡng **chặn xuất bản** theo mức ảnh hưởng: chẳng hạn thiếu dữ liệu giao dịch từ một cổng thanh toán, tỷ lệ sai lệch doanh thu vượt mức chấp nhận, hoặc không thể đối soát tổng thanh toán. Quy tắc và quyền phê duyệt cần được quyết định trước, không thay đổi sau khi thấy KPI xấu.

## 10. Quy trình báo cáo và phối hợp điều tra

Khi phát hiện một quan sát bất thường, hãy ghi nhận thành một hồ sơ có thể kiểm tra:

| Trường hồ sơ | Câu cần trả lời |
| --- | --- |
| **ID và vị trí** | Bản ghi thuộc nguồn, bảng, phiên bản, kỳ dữ liệu và khóa nào? |
| **Tín hiệu kích hoạt** | Quy tắc dữ liệu nào bị vi phạm hoặc ngưỡng thống kê nào bị vượt? |
| **Bối cảnh nghiệp vụ** | Sản phẩm, kênh, chương trình, loại giao dịch, khu vực, trạng thái nào? |
| **Nguồn đối chiếu** | Hóa đơn, giao dịch thanh toán, log hệ thống hoặc xác nhận của ai? |
| **Kết luận hiện tại** | Bình thường, ngoại lệ hợp lệ, lỗi, sự cố nghiệp vụ hay chưa xác minh? |
| **Hành động** | Giữ, gắn cờ, sửa, cách ly, chạy lại pipeline hay mở sự cố? |
| **Ảnh hưởng đến số liệu** | Những KPI, phân khúc, mô hình hoặc báo cáo nào có thể đổi? |
| **Người chịu trách nhiệm** | Ai xác minh, ai phê duyệt và khi nào kiểm tra lại? |

Ví dụ phát biểu phù hợp cho quản lý:

> “Báo cáo giao dịch có một sự kiện nạp trùng, một giao dịch sale âm vi phạm quy tắc giả định và hai sự kiện chưa xác minh. Khoản hoàn tiền âm và đơn bán sỉ lớn đã có bằng chứng hợp lệ nên cần giữ. Chúng tôi tạm gắn nhãn kết quả chưa hoàn chỉnh, đối chiếu các sự kiện đang chờ với nguồn thanh toán và sẽ tính lại chỉ số trước khi kết luận doanh thu tăng hay giảm.”

Thông báo này **tách dữ kiện đã thấy khỏi nguyên nhân chưa chứng minh**, đồng thời chỉ rõ hành động tiếp theo. Một khuyến nghị Data Analytics có căn cứ phải luôn cho biết **chất lượng nguồn, cách xử lý ngoại lệ và tác động đến độ tin cậy của kết luận**.

## 11. Những sai lầm thường gặp

1. **“Ngoài 3 độ lệch chuẩn chắc chắn là lỗi.”** Sai: đây là tín hiệu thống kê dưới các giả định nhất định; phân phối lệch, mùa vụ hoặc khách hàng bán sỉ có thể tạo giá trị thật.
2. **“Số âm hoặc số 0 đều không hợp lệ.”** Sai nếu có refund, credit, ưu đãi toàn phần hoặc những quy tắc nghiệp vụ khác cho phép.
3. **“Hai dòng giống nhau thì xóa một.”** Chưa đủ: cần xác định grain và khóa sự kiện; hai đơn khác nhau có thể cùng số tiền, thời điểm và sản phẩm.
4. **“Dữ liệu đã vượt quy tắc thì tự điền giá trị trung bình.”** Không an toàn: thao tác này che giấu lỗi nguồn và làm méo phân phối, biến thiên, phân khúc và dự báo.
5. **“Dữ liệu hiếm chắc chắn không có giá trị kinh doanh.”** Ngược lại, ngoại lệ thật có thể là khách hàng giá trị cao, gian lận, sự cố quan trọng hoặc thay đổi nhu cầu.
6. **“Tỷ lệ dòng lỗi thấp nên bỏ qua được.”** Lỗi ít dòng có thể tập trung ở giao dịch giá trị cao hoặc một nhánh thử nghiệm, gây lệch KPI lớn.
7. **“Cứ loại phần chưa rõ rồi báo cáo như bình thường.”** Thiếu căn cứ: nếu loại, phải công bố phạm vi loại trừ, tỷ lệ bao phủ, tác động và điều kiện cho phép xuất bản.

## 12. Bài tập vận dụng

Sử dụng **tình huống giả định ở mục 6**, trả lời các câu hỏi sau **trước khi xem phần tự đối chiếu**:

1. Vì sao hai sự kiện **E02** và **E05** cùng order_id **O02** không tự động là trùng? Trong khi đó dòng E07 lặp lại có đặc điểm gì khác?
2. Phân loại **E03, E04, E05, E06, E08 và E09** thành ngoại lệ hợp lệ, lỗi dữ liệu hay cần xác minh. Nêu căn cứ.
3. Tính **tổng dòng tiền có dấu của 10 dòng thô** và **tổng của sáu sự kiện đã xác minh hợp lệ**. Vì sao tổng thứ hai chưa phải doanh thu chính thức?
4. Nếu một đoạn mã xóa mọi dòng có **amount_vnd ≤ 0**, những sự kiện hợp lệ nào sẽ bị xóa và việc đó ảnh hưởng cách diễn giải ra sao?
5. Nếu sự kiện **E09** được xác minh là đơn 5.000.000 VND thật, bước xử lý tiếp theo là gì? Nếu phát hiện API gửi nhầm đơn vị, cần những bằng chứng nào trước khi sửa?
6. Với bài toán A/B test, giả sử 80% sự kiện bị cách ly thuộc nhánh B: vì sao không nên chỉ dùng tập còn lại để kết luận nhánh A tốt hơn B?
7. Viết một thông báo ngắn có **quan sát**, **điều chưa biết** và **hành động kiểm chứng** trước khi báo cáo kết quả kinh doanh.

### Tự đối chiếu

1. **E02** là sale, **E05** là refund: cùng đơn nhưng **event_id** khác, mỗi sự kiện có ngữ nghĩa riêng. Hai dòng E07 có cùng event_id và payload nên dòng thứ hai là **bản sao nạp lại** theo hợp đồng giả định.
2. **E03** (quà tặng 0 VND đã duyệt), **E04** (đơn bán sỉ 2.400.000 VND đã xác minh) và **E05** (refund −120.000 VND đã phê duyệt) là **ngoại lệ hợp lệ**; **E06** sale âm là **lỗi quy tắc**; **E08** sale 0 chưa duyệt và **E09** sale 5.000.000 VND chưa có đối chiếu đều **cần xác minh**.
3. Tổng thô **7.640.000 VND**; tổng đã xác minh **2.595.000 VND**. Tổng thứ hai chỉ bao gồm các giao dịch đã xác minh trong mẫu, chưa xử lý các giao dịch đang chờ và chưa phải phép tính doanh thu chuẩn theo chính sách kế toán.
4. **E03** và **E05** sẽ bị xóa dù hợp lệ. Khoản hoàn tiền bị mất có thể làm tổng dòng tiền cao giả; bỏ quà tặng sẽ ảnh hưởng phân tích số giao dịch/chương trình dù giá trị tiền của nó bằng 0.
5. Nếu E09 thật và phù hợp phạm vi đo, **giữ sự kiện**, gắn nhãn giao dịch lớn nếu cần và tính lại KPI. Nếu nghi sai đơn vị, đối chiếu schema API, cấu hình tiền tệ, hóa đơn/giao dịch gốc và log biến đổi trước khi sửa; lưu dấu vết quyết định.
6. Tỷ lệ bản ghi bị cách ly khác biệt mạnh giữa hai nhánh có thể tạo **thiên lệch chọn mẫu**, khiến hiệu ứng ước lượng trên dữ liệu sạch không phản ánh quần thể thử nghiệm. Cần phân tích nguyên nhân thiếu và cơ chế ghi nhận theo nhánh trước.
7. Ví dụ: “Có một bản sao E07 và một sale âm E06 vi phạm quy tắc, đồng thời E08/E09 chưa được xác minh; E03/E04/E05 là ngoại lệ nghiệp vụ hợp lệ. Chưa thể kết luận số tiền chưa đối chiếu là sai hoặc chính xác. Cần xác minh với nguồn thanh toán, sửa phần nạp trùng và cập nhật phạm vi báo cáo trước khi khuyến nghị hành động.”

## Ghi nhớ

**Ngoại lệ nghiệp vụ** là sự kiện khác thường nhưng có thể hoàn toàn thật; **lỗi dữ liệu** là sự sai lệch của việc ghi nhận, biến đổi hoặc biểu diễn sự kiện; **bất thường thống kê** là tín hiệu cần kiểm tra. Hãy bắt đầu từ **định nghĩa và grain**, xác minh bằng **bằng chứng nghiệp vụ**, rồi mới quyết định giữ, sửa hay cách ly. Không xóa ngoại lai để làm số liệu “đẹp” và không che lỗi nguồn. Phân biệt đúng hai loại tình huống này bảo vệ tính trung thực của KPI, phân tích thử nghiệm, phân khúc, dự báo và các khuyến nghị kinh doanh.
