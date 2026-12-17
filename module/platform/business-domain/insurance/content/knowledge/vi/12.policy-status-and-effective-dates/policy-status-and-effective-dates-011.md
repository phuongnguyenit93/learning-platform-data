# Bài tập xác định hiệu lực khi ngày thu phí khác ngày hạch toán

> **Trọng tâm:** Xác định hiệu lực bằng đúng điều khoản và khoản thu đã được kiểm chứng, không lấy ngày hạch toán hoặc ngày người trả bị ghi nợ làm đáp án mặc định. **Nguyên tắc cốt lõi:** Tách các mốc thu, xác minh, ghi sổ và xảy ra sự kiện; chỉ khi đủ điều kiện mới chốt thời điểm bắt đầu, rồi dùng phiên bản hợp đồng tại sự kiện để tiếp tục kiểm tra trách nhiệm và hạn mức.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Tách ngày khách hàng ra lệnh trả tiền, thời điểm thu hợp lệ, thời điểm hoàn tất phân bổ phí và ngày hạch toán.
2. Xác định đúng bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng nếu có và người thực hiện thanh toán.
3. Tính thời điểm hiệu lực từ đúng điều khoản và đủ điều kiện, thay vì lấy ngày gần nhất trên màn hình.
4. Xử lý bằng chứng đến muộn, thanh toán thiếu, sai tham chiếu và thông tin đảo giao dịch mà không sửa lịch sử tùy tiện.
5. Chọn phiên bản hợp đồng tại thời điểm xảy ra sự kiện, sau đó mới kiểm tra phạm vi, mức khấu trừ và giới hạn.
6. Phân biệt hồ sơ bổ sung với yêu cầu mới; nhận ra yêu cầu trùng và số tiền đang cùng sử dụng một hạn mức.
7. Viết kết luận có thể truy vết và bàn giao đúng người quyết định, không biến kết quả đối soát thành lệnh chi trả.

## 1. Bài toán cần giải

Một hồ sơ tổn thất phát sinh sáng Chủ nhật. Khách hàng đưa biên nhận đóng phí từ thứ Bảy, nhưng màn hình hợp đồng chỉ hiển thị khoản phí vào thứ Ba. Có thể kết luận hợp đồng chưa hiệu lực vào Chủ nhật hay không?

Không thể chỉ nhìn một trong hai ngày. Người phân tích nghiệp vụ bảo hiểm phải xác định **sự kiện nào làm hoàn thành nghĩa vụ phí theo thỏa thuận áp dụng**, bằng chứng của sự kiện đó, các điều kiện hiệu lực còn lại và thời điểm xảy ra tổn thất. Ngày nhập sổ là dữ kiện kế toán; nó không tự động thay thế thời điểm thu tiền được công nhận trong hợp đồng. Ngược lại, một ảnh báo trừ tiền cũng không tự động chứng minh doanh nghiệp bảo hiểm đã nhận đủ phí hợp lệ.

Bài này tập trung vào quyết định nghiệp vụ bảo hiểm, không lặp lại phương pháp BA cơ bản. Các sản phẩm, hợp đồng, tên người, ngày giờ và số tiền trong bài tập đều **giả lập**. Mọi giờ ghi trong bài dùng múi giờ Việt Nam, UTC+07:00. Quy tắc của từng ca được cho ngay trong đề, không phải quy tắc chung của thị trường.

## 2. Đọc nền tảng thực tế, nhưng không suy diễn thay điều khoản

Điều 17 Luật Kinh doanh bảo hiểm trong văn bản hợp nhất số 31/VBHN-VPQH đề cập những nội dung chủ yếu của hợp đồng, trong đó có các bên liên quan, phạm vi bảo hiểm, thời điểm hiệu lực và phí cùng phương thức đóng. Điều 18 đề cập hình thức và bằng chứng giao kết. Vì vậy, bài toán hiệu lực cần dựa trên hồ sơ hợp đồng cụ thể, không chỉ một dòng trạng thái thu phí. [Nguồn: Công báo Chính phủ, văn bản hợp nhất 31/VBHN-VPQH](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-31-vbhn-vpqh-469116.htm).

Trong thực tế vận hành, trang kênh đóng phí của AIA Việt Nam hướng dẫn lưu chứng từ và cung cấp đúng thông tin hợp đồng khi thanh toán; các kênh cũng có cách trả kết quả, biên nhận hoặc xác nhận riêng. Đây là ví dụ cho nhu cầu đối chiếu bằng chứng theo kênh, **không phải căn cứ để áp dụng điều khoản AIA cho sản phẩm giả lập dưới đây**. [Nguồn: AIA Việt Nam, các kênh đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html).

Điều khoản thanh toán trực tuyến của AIA còn phân biệt nhiều mục đích thanh toán, chẳng hạn phí bảo hiểm và khoản tiền cho yêu cầu thay đổi hợp đồng; người thanh toán có thể không phải bên mua trong các điều kiện được quy định. Điều đó nhắc người phân tích kiểm tra **ai trả, trả cho nghĩa vụ nào**, thay vì suy ra người trả tiền đương nhiên sở hữu quyền lợi. [Nguồn: AIA Việt Nam, điều khoản thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html).

Các công thức, quyền thu hộ, cách giữ hạn mức và thời hạn trong những ca còn lại là **giả định giảng dạy được công bố riêng**. Không lấy công thức của ca bảo hiểm tài sản để quyết định bảo hiểm nhân thọ, sức khỏe, bảo hiểm tạm thời, gia hạn đóng phí hoặc khôi phục hợp đồng. Những trường hợp đó phải đọc quy định pháp luật và bộ điều khoản riêng tương ứng.

## 3. Sáu câu hỏi trước khi so ngày

### 3.1. Đang xem nghĩa vụ phí nào?

Một khoản tiền có thể trả phí lần đầu, một kỳ phí tiếp theo, khoản phí của sửa đổi bổ sung, hoặc một nghĩa vụ khác. Hoàn thành một khoản không tự động hoàn thành mọi nghĩa vụ trên hợp đồng.

Tối thiểu cần xác định:

- Mã hợp đồng hoặc hồ sơ yêu cầu; sản phẩm và phiên bản điều khoản.
- Nghĩa vụ cụ thể, kỳ phí, số tiền và loại tiền phải đóng.
- Hạn đóng, điều kiện được công nhận đã đóng và kênh được chấp nhận.
- Tài liệu chấp thuận bảo hiểm, sửa đổi bổ sung hoặc điều kiện còn treo.
- Tình trạng hoàn trả, từ chối hay điều chỉnh liên quan đúng khoản tiền đó.

Ví dụ, hợp đồng đã có hiệu lực không có nghĩa quyền lợi tăng thêm theo một phụ lục cũng đã hiệu lực. Nếu phụ lục cần thẩm định và phí bổ sung, phải kiểm tra riêng cả hai điều kiện.

### 3.2. Ai đang giữ vai trò nào?

| Vai trò | Câu hỏi cần trả lời | Không được suy diễn |
|---|---|---|
| Bên mua bảo hiểm | Ai giao kết, có nghĩa vụ theo hợp đồng và thực hiện quyền của bên mua? | Tên tài khoản chuyển tiền luôn là bên mua |
| Người được bảo hiểm | Quyền lợi, tài sản hoặc trách nhiệm của ai được bảo hiểm trong ca này? | Người xuất trình biên nhận luôn là người được bảo hiểm |
| Người thụ hưởng, nếu có | Hợp đồng chỉ định ai nhận tiền trong trường hợp, phạm vi nào? | Người đóng hộ tự trở thành người thụ hưởng |
| Người thanh toán | Ai thực hiện giao dịch và có căn cứ trả thay nếu cần? | Việc trả thay tự sửa các chủ thể hợp đồng |
| Bên thu/đối tác thu hộ | Có quyền thu đúng loại phí tại đúng thời điểm không? | Có logo doanh nghiệp là đủ chứng minh quyền thu |
| Người phê duyệt nghiệp vụ | Ai được xác nhận hiệu lực và xử lý ngoại lệ? | Nhân viên hạch toán được tự quyết định mọi tranh chấp bảo hiểm |

Trong ca bảo hiểm tài sản, người nhận tiền bồi thường còn có thể phụ thuộc thỏa thuận về bên có quyền lợi liên quan. Không tự thêm một người thụ hưởng nếu hồ sơ hợp đồng không có chỉ định đó.

### 3.3. Mỗi thời điểm đang mô tả sự kiện gì?

| Mốc | Ý nghĩa cần ghi rõ | Chứng minh được gì, chưa chứng minh được gì? |
|---|---|---|
| Khởi tạo thanh toán | Người trả ra lệnh chuyển hoặc bấm thanh toán | Chưa bảo đảm giao dịch hoàn tất |
| Ghi nợ người trả | Tài khoản/thẻ người trả bị trừ tiền | Chưa tự chứng minh tiền đúng người nhận, đúng hợp đồng |
| Thu hợp lệ theo kênh | Bên có thẩm quyền nhận tiền, đáp ứng điều kiện được công nhận | Phải kiểm tra quyền thu, chứng từ, số tiền và quy tắc của sản phẩm |
| Xác minh/phân bổ | Doanh nghiệp kiểm chứng và gắn tiền vào nghĩa vụ cụ thể | Thời điểm thực hiện phân bổ có thể khác thời điểm thu được thừa nhận |
| Hạch toán | Khoản tiền được ghi vào hệ thống sổ hoặc tài khoản phí | Không tự xác định ngày bắt đầu trách nhiệm bảo hiểm |
| Hiệu lực bảo hiểm | Thời điểm trách nhiệm bắt đầu theo điều khoản và các điều kiện | Không đồng nghĩa mọi tổn thất từ đó đều được chi trả |

Thời điểm xảy ra sự kiện bảo hiểm phải đứng riêng để so sánh với khoảng bảo hiểm. Ngày báo tổn thất, ngày nộp hồ sơ, ngày bổ sung chứng từ và ngày xử lý không được tráo làm ngày xảy ra sự kiện.

### 3.4. Mốc nào là mốc nghiệp vụ, mốc nào là lúc doanh nghiệp biết?

Một biên nhận hợp lệ ghi thu lúc 16:20 ngày 19/12 có thể được xác minh vào 09:00 ngày 23/12. Hồ sơ cần giữ cả hai:

- **Sự kiện được xác nhận:** thu hợp lệ lúc 16:20 ngày 19/12.
- **Lúc xác minh và lưu quyết định:** 09:00 ngày 23/12 hoặc thời điểm người có thẩm quyền phê duyệt sau đó.

Xác nhận muộn một sự kiện có thật không giống tự tạo sự kiện thu tiền vào ngày quá khứ. Không đổi ngày 23/12 thành 19/12 để che việc xử lý chậm; cũng không bỏ qua 19/12 chỉ vì dữ liệu được nhập ngày 23/12.

### 3.5. Đủ tiền và đúng nghĩa vụ chưa?

Số tiền trên giấy báo nợ không nhất thiết bằng số được công nhận thanh toán phí. Cần phân biệt phí ngân hàng, số tiền thực nhận, tiền thừa chờ xử lý, khoản trả nhầm hợp đồng, tiền đã hoàn và tiền mới ở trạng thái chờ.

Nếu quy tắc đòi **đủ phí**, hãy tìm thời điểm tổng các khoản hợp lệ, không trùng, đúng nghĩa vụ đạt mức yêu cầu. Không cộng ảnh biên nhận với dòng sao kê nếu cả hai cùng mô tả một giao dịch. Không tự dùng khoản tiền thừa ở hợp đồng A trả cho B nếu chưa có căn cứ phân bổ phù hợp.

### 3.6. Ngoài phí còn điều kiện nào?

Cần kiểm tra cả chấp thuận bảo hiểm, đối tượng được nhận bảo hiểm, thời điểm bắt đầu thỏa thuận và điều kiện đặc biệt có liên quan. Sản phẩm có thể dùng thời điểm khác, có cơ chế riêng hoặc yêu cầu quyết định chấp thuận tiếp theo. Một công thức chỉ có ý nghĩa trong chính phạm vi điều khoản đã cho.

## 4. Quy trình giải bài có thể kiểm chứng

```mermaid
flowchart TD
    A["Nhận yêu cầu xác định hiệu lực"] --> B["Định danh hợp đồng, sản phẩm, nghĩa vụ phí"]
    B --> C["Đọc điều khoản và quyền thu đúng phiên bản"]
    C --> D["Tập hợp chứng từ và các mốc độc lập"]
    D --> E{"Đủ bằng chứng thu hợp lệ, đúng tiền, đúng nghĩa vụ?"}
    E -- "Chưa" --> F["Treo kết luận liên quan, yêu cầu xác minh cụ thể"]
    E -- "Đủ" --> G["Kiểm tra điều kiện hiệu lực khác"]
    G --> H["Xác định thời điểm hiệu lực có căn cứ"]
    H --> I["So với thời điểm sự kiện bảo hiểm"]
    I --> J["Chọn phiên bản hợp đồng tại sự kiện"]
    J --> K["Kiểm tra phạm vi, loại trừ, khấu trừ và hạn mức"]
    K --> L["Kiểm tra bổ sung, trùng và sử dụng hạn mức chung"]
    L --> M["Phê duyệt, lưu căn cứ và bàn giao quyết định"]
    F --> D
```

Điểm dừng ở nhánh thiếu bằng chứng không có nghĩa tự động từ chối bồi thường. Cần nói rõ đang thiếu điều gì, ai xác minh và phần quyết định nào chưa được phép thực hiện. Nếu có tranh chấp về điều khoản, chuyển đúng đầu mối nghiệp vụ/pháp chế, không giải quyết bằng cách tùy chọn ngày thuận tiện.

### Phiếu làm bài tối thiểu

| Nhóm | Nội dung cần điền |
|---|---|
| Định danh | Hợp đồng, nghĩa vụ phí, sản phẩm, phiên bản điều khoản |
| Chủ thể | Bên mua; người được bảo hiểm; người thụ hưởng nếu có; người trả tiền |
| Tiền | Phí phải đóng, từng khoản hợp lệ, khoản chưa xác định, khoản đã hoàn |
| Thời gian | Thu được công nhận; xác minh; hạch toán; hiệu lực; xảy ra sự kiện |
| Căn cứ | Điều khoản, quyền thu tại thời điểm thu, biên nhận và đối soát nguồn |
| Kết luận | Đủ/chưa đủ căn cứ; thời điểm hiệu lực; kết quả kiểm tra điều kiện thời gian |
| Xử lý tiếp | Hồ sơ cần bổ sung, người quyết định, điều kiện đánh giá lại |

## 5. Ví dụ hoàn chỉnh: thu hộ cuối tuần, hạch toán sau sự kiện

### 5.1. Dữ kiện và lời giải đầu-cuối

Sản phẩm tài sản giả lập **KHO-P**, hợp đồng **POL-1211**, bảo hiểm một kho hàng. Đây là một hợp đồng mới, không phải tái tục hay khôi phục. Đề không có bảo hiểm tạm thời; kết luận chỉ dành cho hợp đồng và bộ giả định đã nêu, không dùng để loại trừ khả năng bảo hiểm tạm thời của sản phẩm khác.

**Chủ thể và số tiền:**

- Công ty An Lộc là bên mua và cũng là người được bảo hiểm đối với kho thuộc sở hữu của mình.
- Hợp đồng không chỉ định người thụ hưởng riêng. Người có quyền nhận bồi thường phải được kiểm tra theo hợp đồng và hồ sơ chi trả, không suy từ người đóng phí.
- Chị Hạnh là nhân viên được An Lộc giao thanh toán hộ; không vì vậy trở thành người được bảo hiểm.
- Phí một năm phải đóng: **12.000.000 đồng**. Không có phí ngân hàng khấu trừ vào khoản này trong ca.
- Đối tác C được doanh nghiệp bảo hiểm ủy quyền thu đúng loại phí này trong khoảng thời gian bao trùm ngày 19/12/2026. Hồ sơ có bản ủy quyền **AUTH-C/v2** đã kiểm chứng.

**Quy tắc giả lập đã là một phần của thỏa thuận áp dụng:**

1. Thời điểm bắt đầu được yêu cầu là **00:00 ngày 20/12/2026**; kết thúc lúc **00:00 ngày 20/12/2027**, không bao gồm thời điểm kết thúc.
2. Với hợp đồng này, thời điểm bắt đầu trách nhiệm là mốc muộn hơn giữa thời điểm bắt đầu được yêu cầu, thời điểm hoàn tất chấp thuận bảo hiểm và thời điểm thu đủ phí hợp lệ.
3. Quy tắc kênh **PAY-RULE/v3** công nhận thu qua C tại thời điểm C thực nhận đủ tiền và cấp biên nhận hợp lệ, khi C có thẩm quyền thu. Ngày C chuyển tiền tiếp cho doanh nghiệp và ngày hạch toán có thể muộn hơn; hai ngày này không thay thế mốc thu nói trên.
4. Không có điều kiện hiệu lực còn treo khác; không có thỏa thuận nhận bảo hiểm hồi tố nếu tiền thực sự được thu sau thời điểm yêu cầu.
5. Một dòng hạch toán chậm không tự phủ nhận biên nhận hợp lệ; biên nhận chưa được kiểm chứng cũng chưa đủ để người xử lý tự phê duyệt.

**Dòng thời gian và chứng cứ:**

| Mốc | Sự kiện | Bằng chứng trong đề |
|---|---|---|
| 18/12/2026 14:00 | Hai bên hoàn tất giao kết theo hồ sơ hợp đồng | POL-1211/v1 và xác nhận giao kết |
| 19/12/2026 15:00 | Chấp thuận bảo hiểm hoàn tất | UW-1211, người có thẩm quyền xác nhận |
| 19/12/2026 16:20 | C thực nhận 12.000.000 đồng từ chị Hạnh, ghi đúng POL-1211 và nghĩa vụ phí lần đầu | Biên nhận RC-778 và sổ thu của C |
| 20/12/2026 00:00 | Mốc bắt đầu yêu cầu | POL-1211/v1 |
| 20/12/2026 10:00 | Tổn thất kho xảy ra | Biên bản sự kiện EV-20, thời gian đã thống nhất |
| 21/12/2026 09:00 | Bên mua thông báo tổn thất | FNOL-1211; không phải ngày xảy ra tổn thất |
| 23/12/2026 09:00 | Khoản phí được hạch toán; bộ phận đối soát xác minh RC-778 với sổ thu và quyền thu, xác nhận không bị hủy/hoàn | ACC-923 và kết quả đối soát REC-1211 |
| 23/12/2026 11:00 | Chuyên viên hoàn tất phiếu xác định hiệu lực để người có thẩm quyền duyệt | Phiếu DEC-1211/r1 |

Trước 23/12, màn hình thu phí còn hiển thị chưa hạch toán. Sau 23/12, màn hình cho thấy ngày hạch toán 23/12. Hồ sơ đối soát xác nhận **thu thực tế hợp lệ lúc 16:20 ngày 19/12**, chứ không nói tiền được thu lần đầu ngày 23/12.

**Yêu cầu:**

1. Lập danh sách mốc không được gộp.
2. Tính thời điểm bắt đầu trách nhiệm trong ca và kiểm tra điều kiện thời gian của sự kiện 20/12 lúc 10:00.
3. Chỉ ra vì sao cả hai kết luận “chưa hạch toán nên chưa bảo hiểm” và “có biên nhận nên chắc chắn trả tiền” đều chưa đúng.
4. Viết một kết luận ngắn để chuyển xử lý tổn thất; nêu phần chưa thể kết luận từ đề.
5. Xác định cần lưu gì để giải thích việc ngày hiệu lực sớm hơn ngày hạch toán mà không che lịch sử xử lý.

<details>
<summary>Tự đối chiếu lời giải ca chính</summary>

### Bước 1: Tách đúng các mốc

Cần giữ riêng ít nhất: giao kết 18/12; chấp thuận 19/12 lúc 15:00; thu đủ hợp lệ 19/12 lúc 16:20; bắt đầu yêu cầu 20/12 lúc 00:00; sự kiện 20/12 lúc 10:00; thông báo 21/12; xác minh và hạch toán 23/12; lập/phê duyệt quyết định xác định hiệu lực sau xác minh.

Không đổi ngày thông báo thành ngày sự kiện; không đổi ngày lập phiếu xác định thành ngày thu. Giờ chấp thuận và giờ thu đều cần giữ dù trong ca này cùng sớm hơn ngày bắt đầu yêu cầu.

### Bước 2: Áp dụng đúng công thức của đề

```text
Bắt đầu yêu cầu:          20/12/2026 00:00
Chấp thuận hoàn tất:      19/12/2026 15:00
Thu đủ phí hợp lệ:        19/12/2026 16:20
Mốc muộn nhất:            20/12/2026 00:00
Ngày hạch toán:           23/12/2026, không phải biến của công thức này
```

Thời điểm bắt đầu trách nhiệm theo dữ kiện đã kiểm chứng là **00:00 ngày 20/12/2026**. Sự kiện lúc 10:00 cùng ngày nằm sau mốc bắt đầu và trước mốc kết thúc. Ca **đạt điều kiện thời gian đang xét**.

Ngày hạch toán không bị xóa hoặc sửa thành 19/12. Hồ sơ quyết định dẫn đến REC-1211, RC-778, AUTH-C/v2, PAY-RULE/v3 và chấp thuận UW-1211. Người có thẩm quyền xác nhận kết luận; chuyên viên không tự tạo ngoại lệ về nhận bảo hiểm.

### Bước 3: Giới hạn kết luận

“Chưa hạch toán nên chưa bảo hiểm” bỏ qua điều khoản công nhận thu của C. “Có biên nhận nên chắc chắn trả tiền” bỏ qua kiểm chứng quyền thu, điều kiện hiệu lực khác và toàn bộ bước xác định trách nhiệm đối với tổn thất.

Đề chưa cho đủ dữ kiện để kết luận phạm vi rủi ro cụ thể, loại trừ, mức tổn thất được chấp nhận, khấu trừ, hạn mức còn lại, yêu cầu trùng hoặc người nhận tiền cuối cùng. Do đó **chưa được suy ra một khoản bồi thường**.

Một kết luận bàn giao phù hợp:

> Theo POL-1211/v1 và PAY-RULE/v3, đối soát REC-1211 xác nhận C có quyền thu và đã thu đủ 12.000.000 đồng lúc 16:20 ngày 19/12/2026. Cùng với chấp thuận UW-1211, thời điểm bắt đầu trách nhiệm được xác định là 00:00 ngày 20/12/2026. Sự kiện EV-20 lúc 10:00 ngày 20/12 đạt điều kiện thời gian này. Chuyển thẩm định tổn thất để kiểm tra phạm vi, khấu trừ, hạn mức và các điều kiện chi trả; đây chưa phải phê duyệt bồi thường.

Đây là kết luận của ca giả lập, không phải một mẫu thông báo được phép gửi cho khách hàng khi chưa có phê duyệt.

### Bước 4: Giữ được lịch sử

Phiếu cần lưu dữ kiện được xác nhận, lúc xác minh, người xác minh, bộ chứng từ và người duyệt; giữ nguyên ngày hạch toán thật. Nếu trước đó có nhận định tạm thời “chờ đối soát”, giữ nhận định đó cùng lý do thay đổi, không biến nó thành quyết định cuối cùng từ ngày 19/12.

</details>

### 5.2. Những thay đổi làm kết quả khác đi

Mỗi dòng dưới đây là **một biến thể độc lập** của ca chính; không cộng dồn các thay đổi.

| Chỉ thay dữ kiện này | Hệ quả cần phân tích |
|---|---|
| Thu 10.000.000 đồng ngày 19/12; 2.000.000 đồng còn lại được thu hợp lệ ngày 20/12 lúc 11:00 | Theo quy tắc đủ phí đã cho, bắt đầu lúc 11:00 ngày 20/12; sự kiện 10:00 ở trước mốc bắt đầu |
| Khách bị trừ tiền ngày 19/12 nhưng nguồn đối soát xác nhận thu hợp lệ ngày 20/12 lúc 11:00 | Không lấy ngày ghi nợ thay ngày thu; kết quả thời gian như dòng trên nếu không có cơ chế công nhận khác |
| Chỉ có ảnh biên nhận; chưa kiểm tra được C có quyền thu ngày 19/12 không | Chưa đủ căn cứ chốt mốc thu theo kênh; cần xác minh quyền thu và giao dịch, không tự kết luận chắc chắn có hoặc không có bảo hiểm |
| Thu hợp lệ đúng 19/12, nhưng chấp thuận bảo hiểm chỉ hoàn tất 20/12 lúc 12:00 | Công thức của ca cho mốc bắt đầu 12:00; đóng đủ sớm không loại bỏ điều kiện chấp thuận |
| Có thông báo đảo giao dịch, nhưng chưa biết đảo khoản nào và vì sao | Mở xác minh liên kết với giao dịch gốc; không mặc định mọi đảo giao dịch đều làm mất hiệu lực từ đầu |
| Hợp đồng khác quy định mốc công nhận phí khác PAY-RULE/v3 | Đọc lại hợp đồng khác; không mang kết quả 00:00 ngày 20/12 sang áp dụng |

Biến thể không đủ phí là một kết luận theo bộ điều khoản được cho, không phải cách bỏ qua cơ chế gia hạn đóng phí hoặc bảo hiểm tạm thời ở sản phẩm có quy định riêng.

### 5.3. Phiếu đầu ra hoàn chỉnh và bàn giao

Một phiếu tốt cho biết **đã quyết định gì và chưa quyết định gì**. Không chỉ viết “đã thu phí, hợp đồng active”. Trạng thái hiện tại phục vụ vận hành chưa chắc biểu đạt được trạng thái tại ngày sự kiện quá khứ.

Để khép kín **ví dụ giả lập** đến lúc bàn giao, bổ sung các sự kiện sau: chuyên viên CV-01 lập DEC-1211/r1 lúc 11:00 ngày 23/12/2026; trưởng nhóm PD-01, đã được phân quyền phê duyệt xác định hiệu lực của POL-1211, duyệt lúc 11:30; chuyên viên thẩm định tổn thất TL-02 xác nhận tiếp nhận lúc 11:45 cùng ngày. Đây là dữ kiện mô phỏng của sản phẩm mẫu, không phải bằng chứng về một phê duyệt ngoài đời và không bổ sung dữ kiện để duyệt bồi thường.

| Trường | Giá trị minh họa |
|---|---|
| Phiếu | DEC-1211/r1, ca giả lập POL-1211 |
| Đối tượng quyết định | Thời điểm bắt đầu trách nhiệm của POL-1211/v1 và điều kiện thời gian của EV-20 |
| Chủ thể | Bên mua/người được bảo hiểm: An Lộc; người thanh toán hộ: chị Hạnh; không chỉ định người thụ hưởng riêng |
| Nghĩa vụ phí | Phí lần đầu một năm, 12.000.000 đồng |
| Căn cứ điều khoản | POL-1211/v1; PAY-RULE/v3; điều kiện chấp thuận đã hoàn tất |
| Chứng minh quyền thu | AUTH-C/v2, có hiệu lực tại lúc C thu |
| Chứng minh giao dịch | RC-778, sổ thu C, REC-1211; xác nhận đủ tiền, đúng nghĩa vụ, không hoàn/hủy |
| Mốc thu được xác nhận | 19/12/2026 16:20 |
| Mốc chấp thuận | 19/12/2026 15:00, UW-1211 |
| Mốc bắt đầu xác định | 20/12/2026 00:00 |
| Hạch toán và lúc biết | ACC-923 ngày 23/12/2026; đối soát xác nhận ngày 23/12/2026 |
| Sự kiện dùng để so | EV-20, 20/12/2026 10:00; thông báo 21/12 không thay thế mốc này |
| Kết quả trong phạm vi | Đạt điều kiện thời gian theo dữ kiện đã xác minh |
| Chưa xác định | Phạm vi sự kiện, loại trừ, khấu trừ, giới hạn, quỹ còn lại, trùng hồ sơ, người nhận và số chi |
| Người lập | CV-01, 23/12/2026 11:00, DEC-1211/r1 |
| Phê duyệt nghiệp vụ | PD-01, trưởng nhóm có phân quyền, 23/12/2026 11:30; nhật ký AP-1211 xác nhận duyệt kết luận điều kiện thời gian, không duyệt số chi |
| Bàn giao và tiếp nhận | TL-02, 23/12/2026 11:45; biên nhận HO-1211 ghi nhận đã nhận DEC-1211/r1, POL-1211/v1, PAY-RULE/v3, AUTH-C/v2, RC-778, sổ thu C, REC-1211, ACC-923, UW-1211 và EV-20 |
| Trạng thái sau bàn giao | Xác định hiệu lực đã được duyệt; hồ sơ tổn thất chuyển sang thẩm định phạm vi và quyền lợi, chưa có quyết định chi tiền |
| Điều kiện đánh giá lại | Chứng từ gốc/điều khoản/giờ sự kiện được xác nhận sai, giao dịch điều chỉnh có liên quan hoặc phát hiện thiếu điều kiện |

Phiếu đã khép kín phần xác định hiệu lực: có đầu vào được đối soát, phép tính, kết luận giới hạn, phê duyệt và xác nhận tiếp nhận. Phần “chưa xác định” là ranh giới công việc bàn giao, không phải ô bỏ trống được phép hiểu thành đã đạt. Không lưu tên, số tài khoản hay giấy tờ cá nhân không cần thiết vào tài liệu trao đổi rộng.

### 5.4. Ba lựa chọn thiết kế và lý do

**Vì sao dùng ngày thu thay vì ngày hạch toán?** Vì đúng PAY-RULE/v3 của ca đã công nhận sự kiện thu của C và có đủ chứng cứ. Không phải vì mọi ngày thu đều ưu tiên ngày hạch toán trong mọi sản phẩm.

**Vì sao không lùi ngày hạch toán?** Vì ngày ghi sổ phản ánh một hoạt động thật khác với thu tiền; cần bảo toàn dấu vết để giải thích việc xử lý chậm và đối chiếu sổ. Xác định đúng hiệu lực không đòi hỏi làm các ngày trùng nhau.

**Vì sao chưa thể duyệt tiền?** Vì cửa kiểm tra thời gian chỉ là một phần của trách nhiệm bảo hiểm. Tính tiền phải dùng điều khoản tại sự kiện và dữ liệu quyền lợi/hạn mức đã được xác minh, kể cả khoản đang giữ và yêu cầu khác.

## 6. Bài thực hành

Năm ca dưới đây độc lập, từ nhận diện mốc đơn giản đến thanh toán thiếu, phân bổ chưa rõ, hạn mức dùng chung và điều chỉnh chứng cứ. Không mang số tiền, điều khoản hoặc kết luận của ca trước sang ca sau. Với mỗi ca, tự lập kết quả trước khi mở đáp án.

### 6.1. Bài tập 1: hai cách hiển thị ngày, một giao dịch

#### Đề bài

Ca độc lập **BT-01** thuộc sản phẩm tài sản giả lập T1. Không liên quan đến POL-1211.

- Bên mua và người được bảo hiểm: Công ty Sao Nam; không chỉ định người thụ hưởng riêng.
- Bắt đầu yêu cầu: 00:00 ngày 05/01/2027. Chấp thuận hoàn tất 15:00 ngày 04/01/2027.
- Phí phải đóng: 8.000.000 đồng. Các điều kiện khác đã đủ.
- Quy tắc T1: bắt đầu là mốc muộn nhất của bắt đầu yêu cầu, chấp thuận và thu đủ phí hợp lệ; biên nhận hợp lệ của quầy thu được ủy quyền là căn cứ mốc thu. Không có cơ chế khác cần xét.
- Quầy thu được ủy quyền nhận đủ phí 16:00 ngày 04/01; biên nhận Q-01 đúng hợp đồng, đối soát xác nhận hợp lệ, không hoàn/hủy.
- Hạch toán lúc 08:00 ngày 06/01. Sổ thu và hạch toán cùng tham chiếu Q-01, không phải hai khoản tiền.
- Sự kiện xảy ra lúc 07:30 ngày 05/01. Hồ sơ được nộp ngày 08/01.

**Hãy làm:** xác định thời điểm bắt đầu; trả lời có được cộng 8 triệu ở sổ thu với 8 triệu ở hạch toán thành 16 triệu không; viết một điều kiện nghiệm thu thể hiện đúng mốc so sánh. Chỉ kết luận về thời gian, chưa đánh giá phạm vi chi trả.

<details>
<summary>Đáp án bài tập 1</summary>

Mốc bắt đầu là 00:00 ngày 05/01/2027. Sự kiện lúc 07:30 nằm trong khoảng đã bắt đầu. Hạch toán ngày 06/01 và nộp hồ sơ ngày 08/01 không thay đổi mốc xảy ra sự kiện.

Không cộng thành 16 triệu. Q-01 là một giao dịch được phản ánh qua hai nguồn chứng cứ. Phí hợp lệ là 8 triệu, vừa đủ nghĩa vụ.

Điều kiện nghiệm thu nghiệp vụ:

```text
Cho biết Q-01 đã được xác minh là khoản thu hợp lệ đủ 8 triệu,
chấp thuận hoàn tất trước 00:00 ngày 05/01,
và điều khoản T1 công nhận mốc thu của quầy được ủy quyền;
khi xác định hiệu lực cho sự kiện 07:30 ngày 05/01,
thì kết quả mốc bắt đầu là 00:00 ngày 05/01,
đồng thời giữ ngày hạch toán thật là 06/01 và không cộng tiền hai lần.
```

Kết quả này không được diễn đạt thành “phải chi trả” nếu chưa kiểm tra các điều kiện trách nhiệm khác.

</details>

### 6.2. Bài tập 2: đóng thiếu rồi bổ sung

#### Đề bài

Ca độc lập **BT-02**, bảo hiểm tài sản giả lập T2:

- Công ty Mộc Lan là bên mua và người được bảo hiểm; không có người thụ hưởng riêng.
- Phí phải đóng là 15.000.000 đồng; bắt đầu yêu cầu 00:00 ngày 10/01/2027; chấp thuận và mọi điều kiện khác hoàn tất ngày 09/01 lúc 12:00.
- Điều khoản T2 chỉ bắt đầu khi đủ phí hợp lệ, không có bảo hiểm tạm thời hay cơ chế nhận trước khi đủ phí trong ca. Mốc bắt đầu là mốc muộn nhất giữa bắt đầu yêu cầu, chấp thuận và thu đủ.
- Khoản A: 12.000.000 đồng thu hợp lệ 16:00 ngày 09/01.
- Khoản B: 3.000.000 đồng thu hợp lệ 09:15 ngày 10/01.
- Cả A và B đúng nghĩa vụ, không trùng, không hoàn; cùng được hạch toán ngày 12/01.
- Sự kiện X xảy ra 08:40 ngày 10/01; sự kiện Y độc lập xảy ra 10:00 ngày 10/01. Thời điểm sự kiện đều đã được xác minh. Không có tranh chấp giờ.

**Hãy làm:** tính thời điểm đủ phí và bắt đầu; kiểm tra điều kiện thời gian của X, Y; giải thích vì sao không chia tỷ lệ 12/15 để cho X “được bảo hiểm 80%”.

<details>
<summary>Đáp án bài tập 2</summary>

Thời điểm đủ phí là 09:15 ngày 10/01; trước đó mới có 12 triệu trên nghĩa vụ 15 triệu. Mốc bắt đầu trách nhiệm là 09:15 ngày 10/01 theo chính công thức T2.

- X lúc 08:40 ở trước mốc bắt đầu, không đạt điều kiện thời gian của ca.
- Y lúc 10:00 ở sau mốc bắt đầu và được tiếp tục kiểm tra các điều kiện bảo hiểm khác.

Ngày hạch toán 12/01 không làm Y trở thành sự kiện trước hiệu lực. Ngược lại, hạch toán đủ 15 triệu vào 12/01 cũng không làm X tự được bảo hiểm hồi tố từ 00:00 ngày 10/01.

Không có điều khoản nào trong đề cho bảo hiểm tỷ lệ khi thiếu phí. Tỷ lệ đã đóng không tự chuyển thành tỷ lệ trách nhiệm. Nếu thực tế sản phẩm có quy định khác, phải nhận diện và áp dụng đúng quy định đó, không biến đáp án của T2 thành nguyên tắc thị trường.

</details>

### 6.3. Bài tập 3: ghi nợ đúng ngày, nhưng chưa biết trả cho nghĩa vụ nào

#### Đề bài

Ca độc lập **BT-03**:

- Công ty Hải Đăng là bên mua hai hợp đồng tài sản A và B, đồng thời là người được bảo hiểm; không có người thụ hưởng riêng.
- Hợp đồng A cần 6.000.000 đồng phí lần đầu; B cần 6.000.000 đồng phí cho một quyền lợi tăng thêm. Đây là hai nghĩa vụ độc lập.
- Người thanh toán là anh Khoa, nhân viên được giao trả thay. Ngày 14/01/2027, tài khoản của anh bị trừ 6.000.000 đồng vào 16:00.
- Nội dung chuyển tiền chỉ có tên công ty. Chưa xác nhận hợp đồng hoặc mục đích. Ngân hàng xác nhận tiền đến tài khoản doanh nghiệp bảo hiểm lúc 16:03 cùng ngày; doanh nghiệp đưa vào khoản chờ phân bổ ngày 15/01.
- Điều khoản của A và phụ lục B đều cần đúng phí được công nhận cho đúng nghĩa vụ; không có quy tắc tự phân bổ số tiền này cho cả hai. Chưa có tài liệu xác nhận ý định trả phí và căn cứ phân bổ.
- Một sự kiện liên quan quyền lợi tăng thêm của B xảy ra 08:00 ngày 15/01. Đề chưa cho đủ điều kiện hiệu lực còn lại của phụ lục B.

**Hãy làm:** có thể kết luận B đã có hiệu lực không; cần bổ sung đúng thông tin nào; xác định sai lầm nếu chuyên viên chọn B chỉ vì B vừa có tổn thất; người trả tiền có trở thành người thụ hưởng không?

<details>
<summary>Đáp án bài tập 3</summary>

Chưa đủ căn cứ kết luận quyền lợi tăng thêm của B có hiệu lực. Đã có chứng cứ ghi nợ và tiền đến tài khoản doanh nghiệp, nhưng chưa xác định đúng nghĩa vụ và chưa đủ điều kiện hiệu lực phụ lục B. “Đã nhận tiền” và “đã đủ phí của B” chưa phải cùng một kết luận.

Cần làm rõ ít nhất:

1. Yêu cầu thanh toán, chỉ dẫn và chứng từ có từ trước giao dịch; ý định trả A hay B được xác nhận bởi người có thẩm quyền của bên mua theo thủ tục áp dụng.
2. Giao dịch gốc, số tiền thực nhận, việc hoàn/hủy, tính duy nhất của giao dịch.
3. Quy định xử lý khoản chờ phân bổ, căn cứ chọn nghĩa vụ và thời điểm được công nhận khi bổ sung thông tin muộn.
4. Hồ sơ chấp thuận phụ lục B, thời điểm yêu cầu bắt đầu và mọi điều kiện liên quan.
5. Thời điểm sự kiện và tài liệu xác nhận nếu cần đối chiếu chi tiết.

Không tự ghi “B được trả phí từ 14/01” chỉ vì người yêu cầu muốn hưởng quyền lợi. Việc chọn lại mục đích sau khi biết tổn thất cần được kiểm tra và phê duyệt theo căn cứ hợp lệ; không sửa chứng từ gốc. Cũng không lấy 6 triệu sử dụng đồng thời cho A và B, tổng cộng 12 triệu nghĩa vụ.

Anh Khoa không tự trở thành bên mua, người được bảo hiểm hoặc người thụ hưởng vì đã trả thay. Phiếu xử lý phải phân biệt bốn vai trò này.

Kết luận phù hợp là chờ xác minh phân bổ và điều kiện phụ lục; chưa cho phép kết luận cuối cùng về trách nhiệm của B. Phải nêu rõ đầu mối đối soát phối hợp quản lý hợp đồng và người có thẩm quyền quyết định, không chỉ yêu cầu khách “gửi thêm hồ sơ” một cách chung chung.

</details>

### 6.4. Bài tập 4: phiên bản tại sự kiện, hồ sơ bổ sung và hạn mức chung

#### Đề bài

Ca độc lập **BT-04**, không dùng số tiền hoặc ngày của các ca trước. Đây là hợp đồng tài sản giả lập **POL-HM** đang có hiệu lực trong năm 2027; việc đóng phí đã được xác minh đầy đủ. Chênh lệch thu/hạch toán trong hồ sơ đã được xử lý hợp lệ, không còn điều kiện phí treo.

- Công ty Tân Phúc là bên mua và người được bảo hiểm; không chỉ định người thụ hưởng riêng.
- **Phiên bản V1** áp dụng cho sự kiện từ 00:00 ngày 01/01/2027 đến trước 00:00 ngày 01/07/2027: quyền lợi nước rò được bảo hiểm, khấu trừ 5.000.000 đồng mỗi sự kiện; hạn mức gộp năm của quyền lợi này là 100.000.000 đồng.
- **Phiên bản V2** áp dụng cho sự kiện từ 00:00 ngày 01/07/2027: hạn mức năm tăng lên 150.000.000 đồng theo phụ lục, chỉ cho sự kiện thuộc thời gian V2. Đề quy định rõ không tăng quyền lợi hồi tố cho sự kiện trước 01/07.
- Sự kiện E1 xảy ra ngày 28/06/2027. Số tổn thất thuộc phạm vi được chấp nhận là 50.000.000 đồng, trước khấu trừ. Không có giới hạn con hoặc tỷ lệ khác trong ca.
- Hồ sơ E1 nộp ngày 02/07; tài liệu bổ sung cùng sự kiện nộp ngày 05/07. Tài liệu bổ sung chỉ xác minh số 50 triệu, không tạo tổn thất hay quyền lợi mới.
- Hồ sơ E2 nộp bởi kênh khác nhưng cùng hợp đồng, địa điểm, sự kiện 28/06 và cùng các hóa đơn của E1. Đối chiếu xác nhận E2 là yêu cầu trùng E1.
- Sự kiện E3 độc lập xảy ra 29/06; số tổn thất thuộc phạm vi là 20.000.000 đồng trước khấu trừ.

**Quy tắc quản lý hạn mức giả lập của POL-HM:**

1. E1 và E3 cùng dùng quỹ hạn mức V1 100 triệu. Khi tính còn khả dụng phải trừ số đã chi và số đã giữ hợp lệ cho các sự kiện khác trong quỹ này.
2. Tại bản đối soát quỹ **r8**, trước xử lý E1/E3, đã chi 20 triệu và đang giữ 30 triệu cho những sự kiện khác. Hai số không trùng nhau; không bao gồm E1/E3.
3. Số đề xuất giữ cho một sự kiện bằng số nhỏ hơn giữa tổn thất thuộc phạm vi sau khấu trừ và số còn khả dụng. Giữ hạn mức chỉ là cam kết nội bộ của bài tập, chưa phải trả tiền cho khách.
4. E1 được xét trước, sau khi giữ thành công quỹ chuyển từ r8 sang r9. Khi xử lý E3 phải kiểm tra lại số còn khả dụng tại r9. Không cho hai người đồng thời chốt theo cùng bản cũ.
5. Khi chuyển một khoản giữ sang chi đúng bằng khoản đó, giải phóng khoản giữ tương ứng trong cùng lần đối soát. Không trừ tiền hai lần. Việc giảm, hủy hoặc tăng một khoản giữ phải có quyết định và lý do.

**Hãy làm:** chọn phiên bản; tính đề xuất của E1 và số có thể giữ cho E3; xử lý tài liệu bổ sung và E2; giải thích điều gì xảy ra khi E1 được chi đúng bằng số đã giữ.

<details>
<summary>Đáp án bài tập 4</summary>

#### Chọn phiên bản trước khi tính

E1 xảy ra 28/06 và E3 xảy ra 29/06, đều trước 01/07, nên dùng **V1**: khấu trừ 5 triệu mỗi sự kiện, hạn mức gộp 100 triệu. Ngày nộp 02/07 và ngày bổ sung 05/07 không cho phép dùng V2. Đề đã loại trừ tăng hồi tố; không lấy hạn mức 150 triệu đang hiển thị hiện tại cho hai sự kiện này.

#### Tính bằng một đơn vị nhất quán

Tất cả số dưới đây dùng **triệu đồng**:

```text
Quỹ V1 tại r8:                    100
Đã chi cho sự kiện khác:           20
Đang giữ cho sự kiện khác:         30
Còn khả dụng trước E1:             100 - 20 - 30 = 50

E1 sau khấu trừ:                   50 - 5 = 45
Giữ cho E1:                        min(45, 50) = 45
Còn khả dụng tại r9:               50 - 45 = 5

E3 sau khấu trừ:                   20 - 5 = 15
Có thể giữ cho E3 theo r9:          min(15, 5) = 5
Còn khả dụng sau khi giữ E3:        0
```

E3 có 15 triệu sau khấu trừ nhưng ở thời điểm đối soát này chỉ còn 5 triệu khả dụng theo quy tắc đề. Phần chưa giữ không tự trở thành một khoản chi được duyệt. Cần ghi rõ thiếu khả dụng, các khoản đang giữ liên quan và điều kiện xem xét lại nếu chúng được giảm/hủy hợp lệ. Không hứa chắc khách được nhận thêm 10 triệu về sau.

#### Bổ sung không tạo lượt hưởng mới

Tài liệu ngày 05/07 được gắn vào E1, giữ liên kết bản gốc và kết quả thẩm định trước/sau. Vì nó chỉ xác minh cùng 50 triệu nên không tính thêm một khoản 45 triệu và không khấu trừ thêm 5 triệu cho một sự kiện không tồn tại.

E2 được xác nhận trùng E1: liên kết đến hồ sơ chính, lưu căn cứ đối chiếu, không lập khoản giữ hay chi thứ hai. Nếu chỉ mới nghi ngờ trùng thì phải kiểm tra thay vì đóng hồ sơ theo cảm tính. Hai sự kiện độc lập có thể cùng một địa điểm và gần ngày nhau; không gộp chỉ vì tên khách giống nhau.

#### Chuyển giữ thành chi không làm giảm quỹ lần nữa

Sau khi E1 và E3 đã giữ, quỹ đang có: đã chi 20; giữ cũ 30; giữ E1 45; giữ E3 5, tổng sử dụng/giữ là 100.

Nếu E1 được duyệt chi đúng 45 triệu: đã chi trở thành 65; giữ E1 giảm từ 45 về 0; giữ cũ 30 và giữ E3 5 không đổi. Tổng vẫn là 100, còn khả dụng vẫn 0. Không được vừa để giữ E1 45 vừa cộng đã chi 45 rồi báo quỹ âm.

#### Điều kiện nghiệm thu chống dùng chung bản cũ

```text
Cho biết quỹ r8 còn 50 triệu và E1 đã giữ 45 triệu thành công tạo r9;
khi một chuyên viên chốt E3 trên bản r8 cũ;
thì phải yêu cầu đối soát lại r9 trước khi ghi nhận,
không chấp nhận kết quả giữ 15 triệu dựa trên số còn 50 triệu cũ.
```

Đây là yêu cầu kiểm soát nghiệp vụ về một hạn mức chung. Không bắt buộc một thiết kế cơ sở dữ liệu cụ thể; cơ chế triển khai phải bảo đảm không cam kết vượt số có thể sử dụng.

</details>

### 6.5. Bài tập 5: chứng từ được sửa sau khi đã có nhận định ban đầu

#### Đề bài

Ca độc lập **BT-05**, sản phẩm tài sản giả lập T5:

- Công ty Phú Gia là bên mua và người được bảo hiểm; không có người thụ hưởng riêng.
- Phí 9.000.000 đồng; bắt đầu yêu cầu 00:00 ngày 03/02/2027; chấp thuận và điều kiện khác hoàn tất ngày 02/02 lúc 14:00.
- Quy tắc T5 giống công thức mốc muộn nhất, nhưng chỉ công nhận thời điểm bên được phép thu thực nhận đủ phí. Không công nhận ngày người trả tạo lệnh là ngày thu; không có cơ chế khác trong ca.
- Ban đầu hồ sơ có ảnh chụp người trả tạo lệnh 16:00 ngày 02/02 và một bản nhập tay ghi “thu 02/02”. Ngày 03/02, hồ sơ mới được đánh dấu **chờ xác minh**, chưa có kết luận hiệu lực cuối cùng.
- Ngày 05/02, đối soát nguồn ngân hàng và sổ thu của bên được phép thu xác nhận: lệnh 02/02 chưa hoàn tất; 9 triệu thực nhận hợp lệ lúc **09:00 ngày 03/02**. Kết quả được người có thẩm quyền xác nhận; dòng nhập tay trước đó sai. Không có khoản thu khác.
- Hạch toán 10:00 ngày 04/02. Sự kiện Z được xác minh xảy ra **08:30 ngày 03/02**; ngày thông báo là 04/02.

**Hãy làm:** tính thời điểm bắt đầu theo chứng cứ đã xác minh; giải thích có phải việc hạch toán muộn làm Z ở ngoài hiệu lực không; viết cách lưu điều chỉnh mà không xóa lịch sử và nêu điều kiện mở lại đánh giá.

<details>
<summary>Đáp án bài tập 5</summary>

Thời điểm bắt đầu theo T5 là **09:00 ngày 03/02/2027**. Sự kiện Z lúc 08:30 ở trước thời điểm đó nên không đạt điều kiện thời gian đang xét.

Nguyên nhân không phải ngày hạch toán 04/02. Nguyên nhân là **thời điểm thu đủ hợp lệ được kiểm chứng là 09:00 ngày 03/02**, muộn hơn sự kiện. Ảnh tạo lệnh 02/02 không thay thế được khoản thu đã hoàn tất. Nếu hạch toán ngay sau 09:00 ngày 03/02 thì kết quả đối với Z vẫn như vậy.

Cần lưu:

- Bản nhập tay cũ và ảnh tạo lệnh, nguồn, thời điểm ghi nhận, tình trạng chưa xác minh.
- Kết quả đối soát mới, giao dịch gốc, người xác minh, thời điểm xác minh và lý do sửa dữ kiện.
- Dữ kiện thu được công nhận: 09:00 ngày 03/02; không sửa thành ngày 05/02 chỉ vì đó là ngày nhận xác nhận.
- Phiên bản phiếu xác định hiệu lực mới liên kết phiếu chờ trước đó, người phê duyệt và các hồ sơ đang chịu ảnh hưởng.
- Ngày hạch toán thực 04/02, không sửa để cho các mốc trông giống nhau.

Đánh giá lại nếu có chứng cứ gốc mới đáng tin cậy về một khoản thu hợp lệ sớm hơn, sai sót ở kết quả đối soát, thời điểm sự kiện hoặc điều khoản áp dụng. Việc một bên không đồng ý với kết luận chưa tự tạo ra ngày thu mới. Nếu đã có quyết định hoặc khoản chi liên quan, xử lý ảnh hưởng theo thẩm quyền riêng, không tự thu hồi hay xóa khoản đã chi.

</details>

## 7. Lỗi thường gặp và cách sửa

| Biểu hiện sai | Hậu quả | Cách sửa hoặc kiểm tra cụ thể |
|---|---|---|
| Dùng duy nhất ngày hạch toán | Bỏ sót khoản thu hợp lệ hoặc đánh giá sai thời gian | Đối chiếu điều khoản kênh và chứng từ nguồn |
| Dùng ngày ghi nợ của người trả cho mọi kênh | Công nhận giao dịch chưa hoàn tất | Kiểm tra người nhận, trạng thái hoàn tất và quy tắc công nhận |
| Coi mọi biên nhận là hợp lệ | Bỏ qua quyền thu hoặc chứng từ không đúng | Kiểm tra bên cấp, quyền thu tại thời điểm đó và đối soát nguồn |
| Có tiền là có hiệu lực | Bỏ qua chấp thuận, đối tượng và điều kiện treo | Liệt kê đủ điều kiện của đúng hợp đồng |
| Đủ một phần phí thì chia tỷ lệ bảo hiểm | Tạo quyền lợi không được thỏa thuận | Tìm điều khoản cho phép; nếu không có, không tự dựng công thức |
| Cộng sổ thu và sổ kế toán như hai khoản tiền | Thổi phồng phí đã đóng | Ghép theo giao dịch gốc, không theo số lượng chứng từ |
| Phân bổ tiền dựa vào nơi vừa xảy ra tổn thất | Làm sai lịch sử nghĩa vụ | Kiểm tra chỉ dẫn, ý định và căn cứ phân bổ hợp lệ |
| Người trả hộ được ghi thành người thụ hưởng | Chi sai chủ thể | Đối chiếu vai trò từ hồ sơ hợp đồng |
| Lấy phiên bản hiện tại khi xử lý sự kiện cũ | Sai phạm vi, khấu trừ hoặc hạn mức | Chọn phiên bản có hiệu lực tại lúc xảy ra sự kiện |
| Lấy ngày nộp/bổ sung thay ngày sự kiện | Dời sự kiện sang kỳ quyền lợi khác | Tách từng loại ngày và xác minh chứng cứ |
| Bổ sung hồ sơ là tạo yêu cầu mới | Tính khấu trừ hoặc giữ hạn mức hai lần | Liên kết về sự kiện và yêu cầu chính, xác minh nội dung bổ sung |
| Dùng hạn mức gốc thay số còn khả dụng | Cam kết vượt quỹ | Đọc số đã chi, đang giữ, điều chỉnh và phiên bản đối soát |
| Hai chuyên viên cùng dùng số dư cũ | Hai hồ sơ cùng chiếm một phần còn lại | Kiểm tra lại quỹ khi chốt, không chỉ khi mở màn hình |
| Chuyển giữ sang chi mà giữ nguyên khoản giữ | Hạn mức bị trừ hai lần | Đối soát hai vế trong cùng lần chuyển trạng thái |
| Mọi đảo giao dịch đều hủy bảo hiểm từ đầu | Kết luận quá phạm vi bằng chứng | Xác định giao dịch bị đảo, nguyên nhân, thời điểm và thẩm quyền xử lý |
| Sửa ngày gốc cho khớp kết luận mới | Mất khả năng giải thích và kiểm toán | Lưu phiên bản, lý do điều chỉnh và người phê duyệt |

## 8. Câu hỏi tự kiểm tra

1. Vì sao cùng một giao dịch có thể có ngày thu, ngày xác minh và ngày hạch toán khác nhau mà không mâu thuẫn?
2. Trường hợp nào ngày ghi nợ của người trả chưa đủ để xác định hoàn thành nghĩa vụ phí?
3. Muốn dùng biên nhận của bên thu hộ phải kiểm tra thêm điều gì ngoài số tiền?
4. Nếu đúng hạn thu đủ phí nhưng chấp thuận chưa hoàn tất, có được dùng ngay ngày thu làm ngày hiệu lực không?
5. Tài liệu bổ sung đến tháng sau có làm sự kiện chuyển sang phiên bản hợp đồng tháng sau không?
6. Vì sao số sau khấu trừ chưa chắc là số có thể giữ hoặc chi?
7. Một khoản đang giữ được chuyển thành đã chi có làm hạn mức giảm thêm lần nữa không?
8. Kết luận “đạt điều kiện thời gian” còn thiếu gì trước khi trở thành quyết định bồi thường?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Các ngày phản ánh các hoạt động khác nhau. Phải giữ định nghĩa, nguồn và thời điểm của từng hoạt động, không ép chúng thành một ngày.
2. Khi lệnh chưa hoàn tất, sai người nhận, sai tham chiếu, bị hoàn/hủy, hoặc điều khoản không công nhận ngày ghi nợ là mốc hoàn thành.
3. Quyền thu tại lúc thu, loại phí được phép nhận, tính hợp lệ của chứng từ, giao dịch gốc, đúng nghĩa vụ và tình trạng hoàn/hủy.
4. Phải áp dụng đầy đủ điều kiện hiệu lực. Trong các ca có công thức mốc muộn nhất, chấp thuận hoàn tất sau sẽ là điều kiện còn chặn; sản phẩm khác cần đọc quy tắc riêng.
5. Không chỉ vì ngày nhận tài liệu. Chọn phiên bản tại ngày xảy ra sự kiện; kiểm tra nội dung bổ sung và hiệu lực của phụ lục liên quan.
6. Còn phải áp dụng giới hạn, quỹ còn khả dụng và các điều kiện trách nhiệm. Khoản đang giữ cho hồ sơ khác có thể cùng sử dụng hạn mức theo quy tắc sản phẩm.
7. Không nếu giải phóng đúng khoản giữ và ghi nhận chi tương ứng, không có thay đổi số tiền khác. Phải tránh trừ hai lần.
8. Còn kiểm tra phạm vi, điều kiện, loại trừ, chứng minh tổn thất, khấu trừ, giới hạn, số còn được chi, trùng hồ sơ, người có quyền nhận tiền và thẩm quyền phê duyệt.

</details>

## 9. Checklist nghiệm thu kết quả xác định hiệu lực

- [ ] Đã xác định đúng hợp đồng, sản phẩm và nghĩa vụ phí, không chỉ tên khách hàng.
- [ ] Đã tách bên mua, người được bảo hiểm, người thụ hưởng nếu có và người thanh toán.
- [ ] Có điều khoản cụ thể về hiệu lực, điều kiện phí và phương thức đóng áp dụng cho ca.
- [ ] Biết đây là phí lần đầu, phí kỳ tiếp theo, phí phụ lục hay nghĩa vụ khác.
- [ ] Đã kiểm tra quyền thu và phạm vi quyền thu tại đúng thời điểm giao dịch.
- [ ] Đã tách tạo lệnh, ghi nợ, thu hợp lệ, xác minh/phân bổ và hạch toán.
- [ ] Không cộng nhiều chứng từ của cùng một giao dịch thành nhiều lần đóng phí.
- [ ] Đã kiểm tra đủ tiền, đúng nghĩa vụ, hoàn/hủy và các khoản chưa rõ phân bổ.
- [ ] Đã kiểm tra điều kiện hiệu lực khác ngoài phí; không tự nhập cơ chế của sản phẩm khác.
- [ ] Thời điểm sự kiện đã tách khỏi ngày thông báo, ngày nộp và ngày bổ sung hồ sơ.
- [ ] Đã chọn phiên bản hợp đồng có hiệu lực tại thời điểm xảy ra sự kiện.
- [ ] Mọi phép tính dùng đúng phạm vi, khấu trừ, giới hạn và đơn vị tiền của phiên bản đó.
- [ ] Đã nhận diện hồ sơ bổ sung, yêu cầu trùng và các sự kiện độc lập.
- [ ] Đã kiểm tra số đã chi, đang giữ và còn khả dụng trong đúng hạn mức chung.
- [ ] Khi chốt nhiều hồ sơ, không sử dụng lại một số còn khả dụng đã cũ.
- [ ] Chuyển giữ sang chi không trừ hạn mức hai lần; điều chỉnh có căn cứ.
- [ ] Kết luận nêu đúng phạm vi: điều kiện thời gian hay trách nhiệm/số tiền đã được duyệt.
- [ ] Chứng cứ đến muộn được lưu cùng thời điểm xác minh, không xóa lịch sử hoặc tự tạo ngày thu quá khứ.
- [ ] Có người quyết định, đầu mối bàn giao và điều kiện đánh giá lại rõ ràng.
- [ ] Phần còn thiếu được nêu thành câu hỏi xác minh cụ thể, không biến thiếu dữ kiện thành từ chối tự động.

## 10. Kết luận

**Ngày thu phí khác ngày hạch toán không tự tạo ra một đáp án về hiệu lực.** Đáp án đến từ đúng điều khoản, đúng nghĩa vụ, khoản thu đã kiểm chứng và đầy đủ điều kiện. Hãy giữ riêng thời điểm sự kiện có thật với lúc doanh nghiệp ghi nhận được sự kiện đó.

Sau cửa kiểm tra thời gian, tiếp tục dùng phiên bản hợp đồng tại ngày xảy ra sự kiện để xác định phạm vi, khấu trừ, giới hạn và số còn được chi. Bằng chứng bổ sung không tự tạo sự kiện mới; yêu cầu trùng không được nhân đôi quyền lợi; nhiều hồ sơ không được cùng chiếm lại một hạn mức còn khả dụng.

## 11. Tài liệu tham khảo

Nguồn chính thức được đối chiếu ngày 17/12/2026. Các nguồn dưới đây hỗ trợ phần nền tảng và ví dụ về vận hành thanh toán; không xác nhận tính áp dụng ngoài đời của sản phẩm, quy tắc hoặc con số giả lập trong bài.

1. [Công báo Chính phủ: Văn bản hợp nhất số 31/VBHN-VPQH về Luật Kinh doanh bảo hiểm, ngày 13/03/2026](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-31-vbhn-vpqh-469116.htm). Đối chiếu Điều 17 và Điều 18 trong bản PDF đính kèm để nhận diện nội dung và bằng chứng hợp đồng.
2. [AIA Việt Nam: Các kênh đóng phí bảo hiểm](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem.html). Tham khảo sự khác nhau giữa kênh thanh toán, thông tin tham chiếu và chứng từ/xác nhận; không suy ra quy tắc hiệu lực chung.
3. [AIA Việt Nam: Điều khoản và điều kiện sử dụng dịch vụ thanh toán trực tuyến](https://www.aia.com.vn/vi/dich-vu/cac-kenh-dong-phi-bao-hiem/dieu-khoan-su-dung-thanh-toan-truc-tuyen.html). Tham khảo phạm vi mục đích thanh toán và trường hợp người thanh toán không phải bên mua theo điều kiện riêng của dịch vụ.
