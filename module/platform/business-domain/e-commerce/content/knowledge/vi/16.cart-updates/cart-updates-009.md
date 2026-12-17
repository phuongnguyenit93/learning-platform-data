# Phân biệt kết quả tính giỏ tạm thời với báo giá còn hiệu lực

> **Trọng tâm bài học:** Phân biệt một phép tính theo dữ kiện đã dùng với quyền sử dụng một báo giá có phạm vi, điều kiện và hạn rõ ràng. **Nguyên tắc cốt lõi:** Còn hạn không tự giữ hàng hoặc giữ mã, còn đơn đã được chấp nhận không mất cam kết chỉ vì báo giá nguồn hết hạn.

## Mục tiêu học tập

- Phân loại kết quả tính tạm, báo giá, sự đồng ý, chỗ giữ và cam kết đơn theo quyền chúng thực sự tạo ra.
- Thiết kế hợp đồng báo giá có chủ thể, tập mua, phạm vi bảo lưu, điều kiện chưa giữ và biên hiệu lực kiểm chứng được.
- Tính và đối chiếu tiền từng đơn vị khi báo giá thay thế thay đổi giá hoặc phân bổ, kể cả khi tổng không đổi.
- Đặc tả kết quả tại biên hết hạn, khi tranh món cuối, gửi lại cùng ý định hoặc chưa rõ kết quả chấp nhận.
- Nghiệm thu việc thu và hoàn theo lịch sử đơn, không theo báo giá mới nhất hoặc số đang hiển thị trên giỏ.

## 1. Tính được một tổng tiền chưa có nghĩa cửa hàng đã cam kết tổng đó

Khách mở giỏ, nhìn thấy 930.000đ, chuyển sang ứng dụng ngân hàng rồi quay lại. Trong khoảng chờ ấy, giá một món có thể thay đổi, mã có thể hết lượt và món cuối có thể được người khác đặt trước. Câu hỏi nghiệp vụ không chỉ là “tổng hiện tại có đúng không?”, mà còn là “con số khách đang nhìn có giá trị gì và được dùng đến khi nào?”.

Một **kết quả tính giỏ tạm thời** giải thích giỏ tại một lần đánh giá. Một **báo giá còn hiệu lực** là một kết quả đã được phát hành theo chính sách xác định rõ nội dung, chủ thể, phạm vi bảo lưu, khoảng hiệu lực và điều kiện sử dụng. Khác biệt không nằm ở màu nền hoặc tên nút. Nó nằm ở quyền cửa hàng cho khách dùng kết quả đó để đi tiếp và những điều cửa hàng buộc phải kiểm tra trước khi nhận đơn.

Trong bài, “báo giá” là đối tượng nghiệp vụ phục vụ việc đặt hàng trực tuyến. Không suy ra một mẫu văn bản pháp lý, một loại hóa đơn hay một mức bảo đảm giống nhau cho mọi nền tảng. Những chính sách xuất hiện trong ví dụ đều là giả định thiết kế được công bố để người học tính và nghiệm thu.

Ba kết luận cần giữ xuyên suốt:

- Tính toán thành công chỉ khẳng định phép tính đã hoàn tất với đầu vào đã dùng. Nó không tự khẳng định dữ liệu còn mới, báo giá còn hạn hay hàng đã được giữ.
- Còn hạn chỉ có ý nghĩa với một nội dung và phạm vi xác định. Khách đổi lượng, đổi nhà bán hoặc đổi phương án giao có thể cần báo giá khác dù đồng hồ cũ chưa hết.
- Sau khi đơn đã được chấp nhận, căn cứ thu, giao và hoàn là cam kết của đơn. Việc báo giá nguồn hết hạn không tự xóa đơn hoặc cho phép định giá lại.

## 2. Tách kết quả tính, báo giá, sự đồng ý và cam kết đơn

Một giỏ có thể trải qua nhiều lần tính trước khi tạo đơn. Nếu chỉ có một trường “giá mới nhất”, hệ thống khó trả lời khách đã đồng ý bản nào, một phản hồi cũ còn được dùng hay không, hoặc vì sao khoản hoàn không bằng giá đang niêm yết.

| Đối tượng | Câu hỏi nó trả lời | Không được tự suy ra |
|---|---|---|
| Nội dung giỏ | Khách đang lưu và chọn mua những dòng, lượng, cấu hình nào? | Tất cả dòng lưu đều được mua hoặc đều đủ hàng |
| Kết quả tính E | Với bộ đầu vào và dữ kiện đã dùng, các lớp tiền là gì? | Một lời hứa bảo lưu đến tương lai |
| Báo giá Q | Nội dung nào được phát hành cho ai, dùng trong khoảng nào, theo chính sách nào? | Có giữ hàng, giữ lượt mã hoặc chấp nhận đơn nếu chưa nêu |
| Sự đồng ý C | Khách đồng ý đúng bản Q và các điều kiện nào? | Đồng ý mọi bản có cùng tổng hoặc mọi thay đổi sau đó |
| Chỗ giữ H | Nguồn hàng hoặc quyền hữu hạn nào đã dành cho giao dịch nào, đến mốc nào? | Đã thu tiền hoặc đã giao hàng |
| Quyết định chấp nhận O | Cửa hàng đã nhận nghĩa vụ đối với tập hàng và sổ tiền nào? | Một nhãn giỏ vẫn được phép sửa ngược lịch sử đơn |
| Giao dịch thu, hoàn | Tiền thực sự đã nhận hoặc trả lại bao nhiêu, đang chờ bao nhiêu? | Hàng trả đã đủ điều kiện bán lại |

Các đối tượng có thể được triển khai chung hoặc tách riêng về kỹ thuật, nhưng yêu cầu nghiệp vụ vẫn phải phân biệt được. Không bắt buộc cứ có báo giá là cần một dịch vụ phần mềm riêng. Điều cần bàn giao là định danh, quan hệ, điều kiện chuyển và kết quả có thể kiểm chứng.

Ví dụ, phản hồi `E-12` tính thành công nhưng thiếu phí giao do địa chỉ chưa được chọn vẫn có ích cho việc xem tiền hàng. Nó không đủ để hiển thị “số tiền cuối cùng đã chốt”. Nếu cửa hàng phát hành Q với phí giao chưa xác định, phải nêu rõ đó là báo giá phạm vi tiền hàng, không biến nó thành báo giá tổng đơn bằng một ô phí mặc định 0đ.

## 3. Đánh giá hiệu lực theo nhiều trục, không dùng một nhãn “mới nhất”

Một bản có thể mới nhất nhưng vẫn thiếu đầu vào. Một bản không mới nhất vẫn có thể được bảo lưu theo chính sách. Vì vậy, “Q có phải bản cuối cùng vừa tính không?” không thay cho câu hỏi “Q có được phép sử dụng cho yêu cầu này không?”.

### 3.1. Các trục phải trả lời độc lập

| Trục đánh giá | Giá trị hoặc kết quả cần phân biệt | Ví dụ |
|---|---|---|
| Tình trạng tính | Chưa tính, đang tính, đủ kết quả, thiếu dữ kiện, lỗi | Có tiền hàng nhưng chưa có phí vùng xa |
| Nội dung đầu vào | Khớp hoặc không khớp tập mua khách đang gửi | Q có A:2, khách gửi A:3 |
| Chủ thể | Đúng người/nhóm khách hoặc phải xét lại | Giỏ khách vãng lai vừa chuyển sang tài khoản thành viên |
| Khoảng hiệu lực | Chưa tới hạn, trong hạn, đã hết hạn | Q dùng trong [09:01, 09:06) |
| Phạm vi bảo lưu | Giá nào được giữ và điều kiện nào còn phải kiểm tra | Giữ đơn giá nhưng chưa giữ lượt mã |
| Tình trạng thay thế | Còn được dùng, bị thu hồi hoặc bị thay thế theo chính sách đã nêu | Q mới phát hành làm Q cũ mất quyền dùng |
| Nguồn lực | Đủ, thiếu hoặc chưa biết chắc kết quả giữ | B cuối đã bị giỏ khác giữ |
| Mức chấp thuận | Chưa đồng ý, đồng ý đúng bản hoặc đồng ý đã lỗi thời | Khách xác nhận Q17 nhưng gửi yêu cầu theo Q18 |
| Kết quả đặt | Chưa có, đang xử lý/chưa rõ hoặc đã có kết quả cuối | Trình duyệt mất phản hồi sau chấp nhận đơn |

Không cần hiển thị chín nhãn này nguyên xi cho khách. Tuy nhiên, dữ liệu và tiêu chí nghiệm thu phải đủ để phân biệt những kết quả có hậu quả khác nhau. Chỉ nhìn thấy “valid=true” không cho biết đó là hợp lệ về cấu trúc, về thời gian hay về khả năng thực hiện.

### 3.2. Khoảng hiệu lực phải có biên rõ

Giả sử Q17 có hiệu lực từ 09:01 đến trước 09:06, cùng ngày và cùng múi giờ UTC+7. Viết thành khoảng **[09:01, 09:06)**: 09:01 được dùng; đúng 09:06 không còn được chấp nhận mới theo Q17. Không dùng cách diễn đạt “khoảng năm phút” nếu bài nghiệm thu cần phân xử tại biên.

Mốc xét trong ví dụ là **lúc cửa hàng đưa ra quyết định chấp nhận đơn**, không phải lúc khách bấm nút hoặc lúc trang nhận phản hồi. Nếu khách bấm 09:05:59 nhưng quyết định chỉ có thể hoàn tất lúc 09:06:01, Q17 không đủ điều kiện cho một chấp nhận mới. Một nền tảng có thể chọn mốc khác, nhưng phải mô tả đủ cơ chế bảo vệ kết quả ở giữa hai mốc; không được vừa hứa theo lúc bấm vừa kiểm tra theo lúc xử lý mà không giải thích.

Gửi lại một yêu cầu đã có O17 là truy xuất kết quả cũ, không phải một lần chấp nhận mới. Vì vậy, sau 09:06 vẫn có thể trả lại O17 hợp lệ nếu nó đã được chấp nhận đúng hạn. Đây là khác biệt quyết định giữa **hết quyền dùng để đặt mới** và **mất lịch sử giao dịch**.

## 4. Viết chính sách báo giá thành một hợp đồng có phạm vi

Cụm “giữ giá năm phút” còn thiếu những nội dung quan trọng: giữ giá cho ai, giữ từng đơn giá hay tổng, có giữ mã không, có giữ phí không, đổi lượng có còn dùng được không và chỗ giữ hàng có tồn tại không?

### 4.1. Bộ câu hỏi tối thiểu trước khi phát hành

| Thành phần hợp đồng | Quyết định cần ghi rõ |
|---|---|
| Người được dùng | Một tài khoản, một giỏ, một lần checkout hay một người mua có thể xác minh |
| Tập mua | Định danh dòng, nhà bán, biến thể, đơn vị mua, cấu hình, lượng được chọn |
| Bối cảnh giao | Địa chỉ/phạm vi vùng, kênh nhận, phương án giao và mức dịch vụ ảnh hưởng tiền |
| Các lớp tiền | Đơn giá, giảm dòng, giảm giỏ phân bổ, phí, hỗ trợ phí, số phải trả |
| Quyền hữu hạn | Lượt mã, điểm, suất quà có được dành sẵn hay còn kiểm tra khi nhận đơn |
| Chính sách giá | Bảo lưu, tính lại hoặc chỉ tham khảo; nền và giới hạn của phần bảo lưu |
| Thời gian | Thời điểm phát hành, đầu/đích khoảng hiệu lực, múi giờ và mốc xét |
| Điều kiện mất quyền dùng | Sửa dữ kiện nào, thay chủ thể nào, thu hồi hoặc thay thế bản nào |
| Thiếu hoặc lỗi | Giữ bản trước, chặn tiếp tục, tính lại, yêu cầu đồng ý hay bỏ phương án |
| Quan hệ với đơn | Bản nào trở thành lịch sử đơn; nhận lại cùng yêu cầu phải trả kết quả nào |

Không cần cho người mua đọc một bảng dài mỗi lần checkout. Người phân tích dùng bảng để phát hiện thiếu sót, sau đó đưa thông tin quyết định vào đúng nơi: dòng thay đổi, thông báo hạn, tóm tắt phạm vi và bước xác nhận.

### 4.2. Không đánh đồng các loại bảo lưu

Có thể thiết kế ba mô hình riêng, không cộng chúng thành một mô hình mặc định:

1. **Ước tính không bảo lưu:** E chỉ là kết quả đánh giá. Khi đặt, tính lại theo điều kiện còn áp dụng và xin đồng ý nếu thay đổi tác động tới quyết định mua.
2. **Báo giá bảo lưu tiền có điều kiện:** Q giữ các lớp tiền đã xác định trong một khoảng, nhưng hàng, quyền hữu hạn hoặc khả năng giao vẫn cần được kiểm tra. Nếu thiếu điều kiện, không được nhận đơn bằng cách giữ nguyên tổng và bỏ bớt hàng.
3. **Báo giá kèm nguồn lực đã giữ:** Q gắn với các H cụ thể. Hợp đồng nêu hàng/điểm/lượt nào đã giữ, hạn từng loại và cách chuyển sang đơn. Hết hạn của Q không được tự suy ra mọi H đều hết ở cùng mốc, trừ khi đó là chính sách đã chốt.

Bài dùng mô hình 2 cho ca chính. Mô hình 3 được nhắc để người học không gắn một lời hứa giữ tồn vào ca chính mà không có dữ kiện.

## 5. Tính tiền theo từng dòng và giữ đúng căn cứ của từng con số

Một Q có tổng đúng nhưng phân bổ sai vẫn gây sai hoàn tiền. Một Q có tổng không đổi nhưng chuyển giảm giá giữa hai dòng vẫn có thể làm thay đổi quyền của khách khi trả một món. Vì vậy, định danh bản tiền phải bao gồm cấu trúc tiền và điều kiện, không chỉ một số tổng.

### 5.1. Chuỗi tính của báo giá mẫu

Trong các ví dụ không có thuế bổ sung ngoài giá đã nêu. Trình tự chính sách được chọn:

1. Chốt đúng tập mua và lượng hợp lệ.
2. Xác định đơn giá theo chính sách bảo lưu hoặc thời điểm tính lại.
3. Tính tiền hàng trước mã; xác định tập xét ngưỡng và tập nhận giảm.
4. Phân bổ mã theo tỷ trọng tiền hàng trong tập nhận, đến từng đơn vị.
5. Tính phí giao và hỗ trợ phí theo phương án khách chọn.
6. Lập tổng, lưu phân bổ và nêu các điều kiện chưa được bảo đảm.

Tất cả số tiền theo đồng nguyên. Với mã phân bổ theo tỷ trọng, lấy phần nguyên trước rồi cấp phần dư cho đơn vị có phần lẻ lớn hơn; nếu bằng nhau, dùng thứ tự định danh đơn vị ổn định. Quy tắc làm tròn là một phần của chính sách ví dụ, không là lựa chọn tùy ý tại lúc hoàn.

### 5.2. Những giá trị cần đối chiếu

- Tổng tiền hàng ròng của các đơn vị phải bằng tổng tiền hàng ròng của dòng và của tập mua.
- Tổng giảm được phân bổ phải bằng đúng mã được chấp nhận, không đưa phần giảm vào dòng không có quyền nhận.
- Số phải trả bằng tiền hàng ròng cộng phần phí khách thực trả và các khoản khác nếu chính sách có nêu.
- Tiền hàng được hoàn cho một đơn vị phải xuất phát từ bản đơn đã chấp nhận, sau khi xét chính sách hủy/trả, không từ E mới nhất của giỏ.
- Phí đã thực hiện, quà 0đ, điểm đã đổi và khoản thu bổ sung không được âm thầm trộn vào giá một đơn vị.

Nếu khách không chọn dòng C, C không làm đủ ngưỡng và không nhận phân bổ của lần mua A/B. Việc C còn hiển thị dưới giỏ không làm nó trở thành một phần báo giá đang được xác nhận.

## 6. Ví dụ hoàn chỉnh: từ con số tạm tính đến báo giá và đơn được chấp nhận

### 6.1. Dữ kiện và chính sách

Ngày trong ví dụ là ngày giả định D, các mốc đều UTC+7. Giỏ G17 của khách K17 có A:2, B:1 được chọn; C:1 giá 200.000đ được lưu nhưng không chọn. Tất cả A/B do cùng nhà bán, đơn vị chiếc, không cấu hình thêm, giao theo một phương án tiêu chuẩn với phí khách trả 30.000đ.

- Tại 09:00, A giá 300.000đ/chiếc, B giá 400.000đ/chiếc.
- M100 giảm 100.000đ nếu tiền A/B trước mã từ 900.000đ; chỉ A/B nhận giảm. Một lượt cho K17; chương trình còn hiệu lực tới trước 12:00.
- Q17 phát hành 09:01, có hiệu lực [09:01, 09:06), bảo lưu các lớp tiền A/B/phí của đúng tập mua và phương án giao đã nêu.
- Q17 **chưa giữ hàng và chưa giữ lượt M100**. Khi chấp nhận phải còn đủ hàng và quyền mã, đồng thời nội dung khách gửi phải khớp Q17.
- Nếu một điều kiện chưa bảo đảm không còn đạt, không tự nhận một phần. Khách được chọn sửa tập mua để nhận Q khác, chờ khi phù hợp hoặc dừng.
- Sửa lượng, cấu hình, nhà bán, chủ thể hoặc phương án giao ảnh hưởng báo giá yêu cầu đánh giá lại. Trong ví dụ, một Q thay thế chỉ thu hồi Q cũ khi quyết định phát hành bản thay thế hoàn tất; trong lúc chưa có Q thay thế, bản cũ chỉ còn dùng nếu chính tập/bối cảnh cũ vẫn được giữ nguyên và còn đủ các điều kiện.
- O được chấp nhận trong hạn có cửa sổ chờ thu/giữ mười phút tính từ lúc chấp nhận. Khi thu đủ thành công trong hạn, phần giữ chuyển sang phục vụ đơn; tác vụ hết chờ thu cũ không giải phóng lượng đang phục vụ.
- Sau giao đủ, khách được chấp nhận trả B. Chính sách ca chính bảo lưu tiền ròng A, không thu hồi M100, không hoàn phí giao đã thực hiện. Đây là giả định riêng của ca, không là quy tắc chung cho mọi chương trình.

### 6.2. E17 và Q17 cùng số nhưng khác giá trị sử dụng

E17 tính lúc 09:00:

| Đơn vị/dòng | Trước mã | Phần M100 | Tiền hàng ròng |
|---|---:|---:|---:|
| A-1 | 300.000đ | 30.000đ | 270.000đ |
| A-2 | 300.000đ | 30.000đ | 270.000đ |
| B-1 | 400.000đ | 40.000đ | 360.000đ |
| Tổng A/B | 1.000.000đ | 100.000đ | 900.000đ |

C không tham gia bảng. Phí 30.000đ làm tổng hiển thị 930.000đ. E17 cho phép khách xem dự kiến, nhưng không có chính sách bảo lưu tự sinh chỉ vì phép tính thành công.

Tại 09:01, cửa hàng phát hành Q17 theo hợp đồng mục 6.1 với đúng các giá trị trên. Tổng vẫn 930.000đ nhưng bây giờ có định danh Q17, phạm vi, thời hạn và điều kiện sử dụng. Một thông báo phù hợp là: “Giá theo lựa chọn này được giữ đến trước 09:06. Hàng và lượt mã sẽ được kiểm tra khi xác nhận đặt.” Không được thay bằng “đã giữ đủ hàng” hoặc “chắc chắn mua được” vì ca này chưa có H.

### 6.3. Giá danh mục đổi trong khi Q17 còn hạn

09:03, giá A hiện tại đổi thành 320.000đ. Khách vẫn giữ A:2/B:1 và phương án giao cũ. Theo chính sách bảo lưu của Q17, không tự thay tiền của Q17. Giao diện có thể giải thích giá hiện tại khác giá được bảo lưu, nhưng phải cho biết bản nào đang dùng khi khách xác nhận.

09:04, đủ A:2/B:1 và lượt M100 còn khả dụng. Khách đã đồng ý Q17; yêu cầu I17 được chấp nhận thành O17:

- Một O17 tham chiếu Q17 và bản nội dung đã đồng ý.
- Một lần giữ A:2/B:1, một lần chiếm quyền M100 theo chính sách chuyển sang đơn.
- Số phải thu 930.000đ; phân bổ tiền A-1/A-2/B-1 là 270.000/270.000/360.000đ.
- Hạn chờ thu/giữ là 09:14, độc lập với hạn Q17 09:06.

Khách gửi lại I17 lúc 09:07 sau khi trình duyệt mất phản hồi. Kết quả là O17 hoặc trạng thái hiện tại của chính I17, không phải thông báo yêu cầu đặt cũ hết hạn rồi tạo đơn mới theo giá 320.000đ. Nếu kết quả I17 chưa rõ, phải giữ trạng thái chưa rõ và tra lại; không đổi sang khóa mới để thử thêm một đơn.

09:08 thu đủ 930.000đ thành công. Khi đồng hồ đến 09:14, tác vụ chờ thu không giải phóng A/B của O17 đã chuyển sang phục vụ. Sau giao đủ, B được nhận trả và khoản 360.000đ được duyệt; trong lúc đang xử lý, quyền đó phải được tính là đã dành cho nghĩa vụ hoàn, chưa phải đã hoàn thành công.

Sau xác nhận hoàn thành công một lần: 930.000 − 360.000 = **570.000đ** = A-1 270.000 + A-2 270.000 + phí 30.000. Một thông báo hoàn đến hai lần không được làm tổng hoàn thành 720.000đ, tăng tồn B hai lần hay hoàn lại lượt M100 trái chính sách.

### 6.4. Nhánh độc lập: chưa đặt trước khi Q17 hết hạn

Nhánh này thay cho mục 6.3 từ trước chấp nhận, không cộng vào O17 đã thành công. Khách chưa có O nào và tới đúng 09:06 mới yêu cầu chấp nhận Q17. Q17 hết quyền dùng để đặt mới; không tự thu 930.000đ và cũng không tự thu giá mới.

Cửa hàng phát hành Q18 lúc 09:06, hiệu lực [09:06, 09:11), dùng A 320.000đ và B 400.000đ. Nền mã vẫn đủ 1.040.000đ, giảm 100.000đ:

| Đơn vị | Giá mới | Giảm theo quy tắc phần dư | Tiền hàng ròng |
|---|---:|---:|---:|
| A-1 | 320.000đ | 30.769đ | 289.231đ |
| A-2 | 320.000đ | 30.769đ | 289.231đ |
| B-1 | 400.000đ | 38.462đ | 361.538đ |
| Tổng | 1.040.000đ | 100.000đ | 940.000đ |

Tổng có phí là **970.000đ**, tăng 40.000đ. Phần giảm lý tưởng của mỗi A là 30.769,2307…đ, của B là 38.461,5384…đ; phần nguyên cộng 99.999đ nên B nhận thêm 1đ. Không làm tròn mỗi dòng độc lập thành một tổng giảm thiếu 1đ.

Khách phải thấy nội dung mới và đồng ý Q18 trước chấp nhận. Nếu sau đó trả một A theo chính sách bảo lưu, tiền hàng của đơn vị ấy là 289.231đ, không phải 270.000đ của Q17. Ròng sau một hoàn A là 970.000 − 289.231 = 680.769đ. Các con số của nhánh Q18 không được dùng để “sửa lại” O17 ở nhánh chính.

### 6.5. Nhánh độc lập: còn hạn nhưng thiếu B hoặc hết lượt mã

Giả sử lúc 09:04 Q17 vẫn còn hạn nhưng B cuối đã được giao dịch khác giữ. Không đủ điều kiện thực hiện Q17. Không chấp nhận đơn chỉ có A mà vẫn thu 930.000đ; không chia lại 100.000đ cho A để giữ một tổng dễ nhìn. Nếu khách chọn A:1/B:1 hoặc A:2 không B, đó là tập mua khác và cần phép tính mới.

Ví dụ sửa thành A:1/B:1 theo các giá 300.000/400.000đ được cửa hàng đưa ra trong một báo giá thay thế riêng: nền 700.000đ không đạt ngưỡng M100. Tổng 730.000đ gồm phí, không phải 660.000đ lấy từ A ròng 270.000 + B ròng 360.000 + phí của Q17. Việc có dùng giá bảo lưu cho tập sửa hay không phải được quy định; phép tính này giả định cửa hàng cho hai đơn giá đó trong bản mới, không suy tự động từ Q17.

Nếu thiếu lượt M100 thay vì thiếu B, cũng cần giải thích quyền nào không còn. Không âm thầm bỏ mã rồi dùng sự đồng ý với 930.000đ làm căn cứ nhận đơn có tổng 1.030.000đ.

### 6.6. Sản phẩm bàn giao BG-G17: hợp đồng, sổ chuyển tiếp và tiêu chí nghiệm thu

Đầu ra dưới đây gói các quyết định của mục 6.1–6.5 thành một bộ có thể giao cho thiết kế, vận hành và kiểm thử. Không thay chính sách mẫu bằng mặc định của một nền tảng. Mỗi báo giá được nhận diện bằng nội dung nghiệp vụ, không chỉ bằng tổng; các mã đơn vị A-1/A-2/B-1 được giữ ổn định qua bảng tiền và hồ sơ trả.

| Thành phần BG-G17 | Giá trị phải lưu hoặc đối chiếu |
|---|---|
| Phạm vi người và hàng | K17/G17; A-1, A-2, B-1 được chọn, cùng nhà bán và phương án giao tiêu chuẩn; C không chọn |
| E17 | Tính 09:00, chỉ dự kiến; không có bảo lưu hoặc giữ phát sinh từ phép tính |
| Hợp đồng Q17 | Phát hành 09:01; [09:01,09:06), UTC+7; bảo lưu giá A/B, M100 trong cấu trúc tiền và phí cho đúng phạm vi, nhưng quyền dùng M100 vẫn có điều kiện còn lượt |
| Phần chưa được dành sẵn | Chưa giữ A/B và chưa giữ lượt mã; đủ tiền trên Q không thay quyết định dành nguồn khi nhận I17 |
| Sự đồng ý và yêu cầu | C17 gắn đúng Q17 và phạm vi; I17 giữ cùng nội dung qua gửi lại; đổi Q hoặc lượng trên I17 là xung đột |
| Kết quả chấp nhận | O17 tại 09:04, tham chiếu C17/Q17; một lần A:2/B:1 và một lượt M100; chờ thu đến trước 09:14 |
| Lịch sử tiền | Tổng 930.000đ, từng đơn vị A-1/A-2/B-1 ròng 270.000/270.000/360.000đ; phí 30.000đ |
| Trả B | R17-B1 chỉ dành quyền cho B-1 được nhận trả hợp lệ; RF17-B1 360.000đ; tiền chờ và thành công tách riêng, tồn B vào kiểm tra không tự thành tồn bán |

Trong hợp đồng này, “bảo lưu M100 trong cấu trúc tiền” không đồng nghĩa dành sẵn một lượt mã. Nếu tới chấp nhận không còn lượt, Q không đủ điều kiện sử dụng; không được lấy sự đồng ý 930.000đ để nhận đơn bỏ mã 1.030.000đ. Quy tắc ấy làm rõ giới hạn bảo lưu tiền có điều kiện của mô hình 2.

**Sổ ca chính.** Để đối chiếu lượng, giả định tại CS02 chỉ còn đúng A:2/B:1 có thể cam kết cho I17 trong nguồn phục vụ, không có biến động khác trên phần lượng ấy. S là tiền đã hoàn thành công lũy kế, P là tiền hoàn đang xử lý; “thực giữ tiền” bằng thực thu trừ S, không tự trừ P trước khi tiền đã trả ra.

| Mốc và sự kiện | Cam kết hàng, báo giá và quyền | Thực thu / S / P / thực giữ tiền |
|---|---|---|
| CS00 — 09:00 nhận E17 | Chỉ kết quả dự kiến A:2/B:1; C ở giỏ không chọn, chưa có giữ | 0 / 0 / 0 / 0đ |
| CS01 — 09:01 phát hành Q17 | Có bảo lưu tiền có điều kiện tới trước 09:06; hàng và lượt vẫn chưa dành sẵn | 0 / 0 / 0 / 0đ |
| CS02 — 09:04 chấp nhận I17 theo C17 | Một O17, giữ A:2/B:1 và chiếm một lượt mã; khả dụng cho giao dịch khác trên phần nguồn này là 0, không nhân lượng vì có cả Q và O | 0 / 0 / 0 / 0đ; nghĩa vụ thu O17 là 930.000đ |
| CS03 — 09:07 gửi lại I17 | Trả O17/trạng thái cùng I17 dù Q hết quyền dùng mới; không giữ thêm hay mở hạn mới | 0 / 0 / 0 / 0đ |
| CS04 — 09:08 thu đủ, tới hạn cũ 09:14 | Giữ chuyển phục vụ O17; tác vụ chờ thu cũ không giải phóng phần đã phục vụ | 930.000 / 0 / 0 / 930.000đ |
| CS05 — xuất và giao đủ | A:2/B:1 đã xuất, không còn giữ cho lượng đã xuất; C vẫn không thuộc O17 | 930.000 / 0 / 0 / 930.000đ |
| CS06 — nhận B-1, chấp nhận R17-B1 và gửi RF17-B1 | B-1 vào kiểm tra, chưa tăng lượng bán; quyền 360.000đ đang dành cho hồ sơ này; A và M100 giữ theo chính sách | 930.000 / 0 / 360.000 / 930.000đ |
| CS07 — RF17-B1 thành công, nhận cùng kết quả lần nữa | Một khoản hoàn 360.000đ; không nhận B hai lần, không tự khôi phục lượt mã; A vẫn thuộc phần khách giữ | 930.000 / 360.000 / 0 / 570.000đ |

CS06 không phải đã hoàn xong: phần cần giữ lại sau quyết toán là 570.000đ nhưng cửa hàng đang thực giữ 930.000đ, trong đó 360.000đ là nghĩa vụ đang thực hiện. Phần có thể cấp thêm cho một hồ sơ hoàn trùng B-1 là 0đ. CS07 mới là mốc đối chiếu tiền ròng với A và phí đã thực hiện.

**Bốn lý do thiết kế:**

1. **Tách E và Q để thông tin không hóa lời hứa ngầm.** Hai bản cùng 930.000đ nhưng chỉ Q có hợp đồng; nhờ vậy giao diện không hứa cả phí hoặc tồn khi dữ kiện chưa đủ.
2. **Gắn chấp thuận vào phạm vi thay vì tổng để bảo vệ quyền sau bán.** Q18 có phần tiền từng món khác Q17; cùng tổng ở một biến thể khác cũng không làm hai bản tương đương. Định danh đơn vị và phân bổ là căn cứ hoàn có thể giải thích.
3. **Nhận diện kết quả I trước xét như đặt mới để không nhân đơn qua biên.** I17 đã thành O17 đúng hạn thì gửi lại 09:07 chỉ đọc kết quả. Nhận diện khóa phải kèm so nội dung; không trả thành công cũ cho yêu cầu đã lén đổi hàng.
4. **Tách đồng hồ và sổ để một tác vụ không phá cam kết khác.** Hạn Q 09:06 không hủy O17; hạn chờ thu 09:14 không giải phóng hàng đã chuyển phục vụ; khoản đang hoàn không là tiền đã trả, nhưng đã chiếm hạn mức hoàn.

| Mã | Given | When | Then có thể quan sát |
|---|---|---|---|
| CS-G1 | Chỉ có E17, chưa phát hành Q | Khách xem 930.000đ | Nhãn dự kiến; không có hạn bảo lưu hoặc giữ A/B phát sinh |
| CS-G2 | Q17 đúng phạm vi, C17 đúng bản, nguồn và lượt đủ | Chấp nhận I17 09:04 | Một O17 930.000đ, một lần A:2/B:1, chờ thu đến 09:14 |
| CS-G3 | Nhánh chưa có kết quả đặt trước đó; Q17 có biên [09:01,09:06) | Quyết định chấp nhận mới đúng 09:06 | Không nhận mới Q17; cần bản được phép dùng và sự đồng ý tương ứng, không tự thu |
| CS-G4 | I17 đã thành O17 ở CS02 | Gửi lại I17 cùng nội dung 09:07 hoặc đổi sang Q18 cùng khóa | Cùng nội dung trả O17, không thêm lượng; đổi nội dung trả xung đột, không sửa O17 |
| CS-G5 | I17 còn chưa rõ kết quả sau mất kết nối | Khách thử gửi lại | Trả chưa rõ/đối chiếu chính I17, không tạo I mới song song hoặc kết luận hết hạn là thất bại |
| CS-G6 | CS06, RF17-B1 360.000đ còn chờ | Cùng hồ sơ hoặc hồ sơ khác xin hoàn trùng B-1 | Không cấp thêm quyền; S=0/P=360.000đ; sau hai xác nhận thành công cùng giao dịch thì S=360.000đ/P=0đ một lần |
| CS-G7 | Nhánh độc lập: Q17 còn hạn nhưng B cuối đã thuộc khách khác | I mới xin nhận đủ Q17 | Không nhận đơn thiếu B hoặc lấy lại B; đưa lý do và lựa chọn để khách quyết định Q khác/dừng |
| CS-G8 | Nhánh mục 9.3: hết giữ hợp lệ, B thuộc khách khác, không tiếp tục | Thực nhận muộn 930.000đ và thông báo lặp | Một khoản thu, một nghĩa vụ hoàn 930.000đ; trước kết quả S=0/P=930.000đ, sau thành công S=930.000đ/P=0đ/ròng=0đ; không hồi sinh nguồn |

CS-G3, CS-G5, CS-G7 và CS-G8 là các nhánh kiểm thử riêng, không cộng vào sổ thành công CS00–CS07. Trong CS-G8, chỉ sau khi lệnh hoàn đã được gửi và đang xử lý mới ghi P=930.000đ; trước đó nghĩa vụ phải hoàn đã có nhưng trạng thái là chờ khởi tạo, không được báo “đang hoàn” hoặc “đã hoàn” sai mốc.

## 7. Khi nào cần tính lại, phát hành lại hoặc chỉ đọc lại kết quả?

Không phải sự kiện nào cũng yêu cầu phát hành Q mới. Phát hành lại vô tội vạ có thể làm mất sự đồng ý, kéo dài hạn sai hoặc khiến khách không biết mình đã đặt thành công.

| Sự kiện | Xử lý của mô hình mẫu | Bằng chứng phải có |
|---|---|---|
| Chỉ mở lại Q17 lúc 09:02, đầu vào không đổi | Đọc Q17 và thời hạn còn lại | Không đổi issuedAt hoặc kéo đích 09:06 |
| Giá danh mục A tăng nhưng Q17 còn bảo lưu đúng phạm vi | Giữ bản Q17; kiểm tra điều kiện chưa bảo đảm khi chấp nhận | Giá lịch sử và căn cứ bảo lưu |
| Khách tăng A từ 2 lên 3 | Tính lại đúng lượng mới và phát hành bản thay thế khi đủ dữ kiện | Chênh lệch theo dòng; sự đồng ý bản mới |
| Khách đổi vùng giao khiến phí hoặc khả năng phục vụ đổi | Đánh giá lại hàng, quyền và phí liên quan | Q tham chiếu vùng/phương án mới |
| Chỉ đổi cách sắp xếp dòng | Không đổi bản tiền nếu nội dung nghiệp vụ không đổi | Định danh đơn vị và phần dư không chạy theo màn hình |
| Dòng C không chọn đổi ghi chú không ảnh hưởng tập mua | Không tự làm Q A/B hết hạn nếu chính sách không coi đó là đầu vào | Phân biệt phiên bản giỏ với phạm vi đầu vào Q |
| Mã đã hết lượt chưa giữ | Chặn sử dụng Q theo điều kiện còn thiếu; đề xuất bản khác | Lý do cụ thể, không báo lỗi giá chung chung |
| Q hết hạn mà chưa có kết quả đặt | Tính/phát hành mới và xin đồng ý nếu tiếp tục | Không thu trước khi xác định bản hợp lệ |
| I17 có O17 nhưng nhận lại sau hạn Q | Trả O17/trạng thái cùng I17 | Không tạo nghĩa vụ mới |
| Đã có O17 và khách xin đổi địa chỉ | Đi theo quy tắc sửa đơn; không sửa Q17 lịch sử | Phiên bản thay đổi đơn và chấp thuận cần thiết |

Nếu triển khai dùng phiên bản toàn giỏ để đơn giản hóa, cần công bố rằng thay đổi bất kỳ dữ kiện nào làm Q mất quyền dùng, kể cả thay đổi không được chọn. Một chính sách theo phạm vi có thể cho phép nhiều thay đổi không liên quan, nhưng phải chứng minh chúng thực sự không tác động ngưỡng, phí, quyền hoặc lượng. Không trộn hai cách để có lợi trong từng lần kiểm tra.

## 8. Xin sự đồng ý đúng nội dung, không chỉ đúng tổng tiền

Một bản Q mới có thể giữ nguyên tổng nhưng thay nhà bán, lịch giao hoặc số tiền của từng đơn vị. Những thay đổi ấy có thể quan trọng hơn một chênh lệch nhỏ của tổng.

### 8.1. Thông tin cần cho khách ra quyết định

Khi có thay đổi, tối thiểu làm rõ:

- Dòng và lượng bị tác động; thay đổi do giá, quyền ưu đãi, phí hay khả năng đáp ứng.
- Số trước/sau của phần có thay đổi; các thành phần tạo ra chênh lệch tổng.
- Phần nào còn được bảo lưu, đến mốc nào; phần nào vẫn phải kiểm tra khi đặt.
- Các lựa chọn thực sự được phép: chấp nhận bản mới, sửa tập mua, chọn cách nhận khác hoặc dừng.
- Hệ quả của lựa chọn: món nào được mua, món nào vẫn ở giỏ, có mất mã hoặc quà không.

Một nút “Đồng ý thay đổi” không nên vừa chấp nhận giá mới vừa âm thầm chọn thêm sản phẩm trước đó không chọn. Khách đồng ý báo giá không có nghĩa cửa hàng được thay một SKU khác để giữ tổng.

### 8.2. Định danh chấp thuận phải theo bản Q

Sự đồng ý nên tham chiếu Q cùng nội dung có ý nghĩa nghiệp vụ. Hai bản cùng tổng không được xem là tương đương chỉ bằng phép so sánh số tiền. Khi khách xác nhận Q17 nhưng tab mới đã phát hành Q18 làm Q17 bị thay thế theo chính sách, phản hồi phải chỉ ra trạng thái và đưa khách tới bản có thể dùng, không ghi nhận Q18 đã được đồng ý.

Ngược lại, một phản hồi E cũ đến sau Q18 không được làm màn hình quay về giá tạm tính, xóa thông báo thay đổi hoặc gắn sự đồng ý của Q18 vào E. Chỉ hiển thị dữ kiện phù hợp với bản đầu vào mà màn hình đang đại diện.

## 9. Tồn cuối, yêu cầu lặp và tiền đến muộn làm lộ mức cam kết thật

### 9.1. Hai báo giá cùng còn hạn có thể cùng nhìn một món cuối

Nếu Q chưa kèm giữ, hai khách cùng có Q còn hạn cho B:1 là tình huống có thể xảy ra. Cửa hàng chỉ được chấp nhận tổng lượng không vượt nguồn thực sự có thể cam kết. Một quyết định phải thành công với đúng lượng; quyết định kia nhận kết quả thiếu hàng hoặc chưa rõ, tùy tình trạng thật, chứ không được cấp một “chỗ giữ logic” thứ hai bằng việc đánh dấu Q hợp lệ.

Khi Q có H, cần phân biệt lượng đó đã trừ khỏi khả dụng cho người khác chưa. Chuyển H sang nghĩa vụ O là đổi bên chịu trách nhiệm của cùng một lượng, không là trừ thêm lần nữa. Đổi báo giá không tạo ra nguồn vật lý mới.

### 9.2. Nhận diện gửi lại trước khi xử lý như đặt mới

Cùng I17 và cùng nội dung phải cho cùng kết quả nghiệp vụ. Cùng I17 nhưng thay Q hoặc lượng là xung đột nội dung, không phải lệnh cập nhật ngầm. Một ý định mới có thể dùng I mới sau khi khách thực sự ra quyết định mới, nhưng không được tạo I mới chỉ vì chưa biết I cũ đã có đơn hay chưa.

Nếu vừa hết hạn Q vừa mất phản hồi tạo đơn, ưu tiên xác định kết quả I cũ. Khi I cũ đã thành công đúng hạn, trả O cũ. Khi I cũ có kết quả không chấp nhận, có thể đưa khách sang quy trình Q mới. Khi chưa rõ, phải giữ trạng thái chưa rõ, không khẳng định thất bại hoặc chạy song song một đơn thử lại.

### 9.3. Tiền đến sau khi nguồn lực đã được giải phóng

Nhánh này độc lập với ca thu thành công 09:08. Giả sử O17 được nhận lúc 09:04, không nhận thu thành công trong cửa sổ, có đủ căn cứ hết giữ/hủy hợp lệ lúc 09:14 và B sau đó đã dành cho đơn khác. Chính sách nhánh này không tiếp tục O17 khi thiếu B và không có chấp thuận thay thế.

Nếu thực nhận muộn 930.000đ, phải ghi nhận khoản thu ấy một lần và mở nghĩa vụ hoàn 930.000đ theo nhánh không tiếp tục. Không hồi sinh Q17, không lấy lại B của khách khác, không ghi đã hoàn trước khi có xác nhận trả tiền. Cùng thông báo thu hoặc hoàn đến lại phải liên kết cùng giao dịch và nghĩa vụ, không mở khoản thứ hai.

Chưa rõ kết quả thanh toán khác với đã xác định không có thu trong hạn. Việc giải phóng chỉ được mô tả khi đủ căn cứ theo chính sách đã chốt; không dùng một tác vụ đồng hồ để xóa trách nhiệm xử lý một giao dịch đang chưa rõ. Nếu có thu một phần hoặc COD, cần định nghĩa riêng điều kiện giữ, chấp nhận và giải quyết tiền, không sao chép nguyên cửa sổ trả trước của ví dụ.

## 10. Dữ liệu và luồng bàn giao cần đủ để giải thích quyết định

### 10.1. Dữ liệu tối thiểu theo mục đích

| Nhóm dữ liệu | Nội dung có ý nghĩa | Dùng để nghiệm thu |
|---|---|---|
| Phạm vi giỏ | Giỏ, chủ thể, các dòng được chọn, lượng và cấu hình, nhà bán | Không lẫn phần lưu mua sau vào ngưỡng |
| Kết quả E | Đầu vào, thời điểm, nguồn dữ kiện, lớp tiền, phần chưa đủ | Không gắn nhãn “cuối cùng” cho phí còn thiếu |
| Hợp đồng Q | Mã Q, bản nội dung, khoảng hiệu lực, phạm vi bảo lưu, điều kiện chưa giữ | Phân biệt còn hạn với đủ hàng |
| Thay thế/thu hồi | Q nguồn, Q thay thế, mốc quyết định và lý do | Không sử dụng bản đã mất quyền dùng |
| Sự đồng ý | Chủ thể, bản Q, tập thay đổi đã đưa ra và lựa chọn | Không lấy đồng ý Q17 áp cho Q18 |
| Lượng và quyền | Nguồn, đơn vị, lượng giữ/chuyển/giải phóng, lượt mã theo ý định | Không giữ B hay tiêu M100 hai lần |
| Đặt hàng | Ý định I, nội dung đã nhận, kết quả và O liên quan | Gửi lại sau hạn trả O cũ |
| Sổ tiền | Phân bổ từng đơn vị của O; thu/hoàn thành công và đang chờ | Hoàn B 360.000đ theo Q17 đã thành đơn |

Chỉ giữ dữ liệu cần để giải thích và vận hành giao dịch; không cần thu thêm thông tin nhận diện nhạy cảm để chứng minh một Q còn hạn. Nếu truy vết khách vãng lai sang tài khoản, chỉ đọc căn cứ chủ thể có liên quan đến quyền được xét.

### 10.2. Luồng quyết định

```mermaid
flowchart TD
    A["Nhận yêu cầu xác nhận một báo giá"] --> L{"Cùng khóa nhưng khác nội dung đã ghi?"}
    L -->|"Có"| M["Trả xung đột và không đổi cam kết"]
    L -->|"Không"| B{"Ý định này đã có kết quả?"}
    B -->|"Đã có"| C["Trả cùng kết quả hoặc trạng thái đã lưu"]
    B -->|"Chưa rõ"| D["Giữ trạng thái chưa rõ và đối chiếu"]
    B -->|"Chưa xử lý"| E{"Nội dung và chủ thể khớp Q?"}
    E -->|"Không"| F["Đánh giá thay đổi và xin đồng ý đúng bản"]
    E -->|"Có"| G{"Q còn quyền dùng tại mốc xét?"}
    G -->|"Không"| F
    G -->|"Có"| H{"Đủ điều kiện hàng và quyền chưa bảo đảm?"}
    H -->|"Thiếu"| I["Thông báo phần thiếu và các lựa chọn hợp lệ"]
    H -->|"Chưa rõ"| D
    H -->|"Đủ"| J["Chấp nhận đúng một đơn và chuyển cam kết"]
    J --> K["Thu giao và hoàn theo lịch sử của đơn"]
```

Sơ đồ biểu diễn các quyết định nghiệp vụ, không khẳng định một phép đọc tồn trước đó đủ bảo đảm cho một lần giữ sau. Bước chấp nhận chỉ thành công khi lượng và quyền cần thiết thực sự được dành đúng một lần cùng kết quả. Nếu giữ một phần rồi thất bại, phải có kết quả xử lý phần đã giữ rõ ràng, không báo “đủ” cho khách trước khi nghĩa vụ được thống nhất.

## 11. Ma trận 24 tiêu chí nghiệm thu theo kết quả quan sát được

Các hàng dưới dùng dữ kiện G17, trừ khi nêu nhánh độc lập. Không cộng tiền hoặc tồn của các nhánh độc lập vào ca O17 chính.

| Mã | Given / When | Then cần quan sát |
|---|---|---|
| BG01 | Chỉ có E17 tính thành công 930.000đ | Hiển thị là dự kiến; không tự có hạn bảo lưu hoặc giữ hàng |
| BG02 | Tiền hàng đủ nhưng chưa biết phí vùng giao | Chỉ nêu phạm vi đã tính; không coi phí thiếu là 0đ để chốt tổng |
| BG03 | Q17 phát hành đúng 09:01 theo hợp đồng | Ghi Q17, nội dung, chủ thể, [09:01,09:06), tiền và điều kiện chưa giữ |
| BG04 | Mở lại Q17 lúc 09:02, không sửa gì | Cùng bản và cùng đích 09:06; không gia hạn do tải lại |
| BG05 | Giá A tăng 320.000đ lúc 09:03, Q17 còn đúng phạm vi | Q17 vẫn có A 300.000đ, tổng 930.000đ theo bảo lưu |
| BG06 | Q17, đủ nguồn, đồng ý đúng bản và chấp nhận 09:04 | Một O17, A:2/B:1, tổng 930.000đ, hạn chờ thu 09:14 |
| BG07 | Chưa có O, quyết định chấp nhận đúng 09:06 | Không chấp nhận mới theo Q17; yêu cầu Q còn quyền dùng |
| BG08 | Q18 dùng A 320.000đ, cùng tập mua | Giảm A-1/A-2/B-1 là 30.769/30.769/38.462đ; tổng 970.000đ |
| BG09 | Q18 khác Q17 nhưng khách chỉ đồng ý Q17 | Không thu hoặc tạo đơn Q18 bằng sự đồng ý cũ |
| BG10 | Hai Q cùng tổng nhưng đổi phân bổ hoặc điều kiện | So sánh nội dung có ý nghĩa, không tự coi là cùng chấp thuận |
| BG11 | Q17 còn hạn, B cuối đã thuộc giao dịch khác | Không nhận đủ đơn giả hoặc tự bỏ B; trả lý do và lựa chọn |
| BG12 | Q17 còn hạn, M100 hết lượt chưa được giữ | Không tự bỏ mã rồi thu tổng cao hơn; cần quyết định bản thay thế |
| BG13 | Khách đổi A:2 thành A:3 | Không dùng Q17 cho lượng mới; tính lại ngưỡng, giảm và phí liên quan |
| BG14 | Khách chọn sửa tập thành A:1/B:1 theo giả định mục 6.5 | M100 mất ngưỡng; tổng mới 730.000đ, không lấy phân bổ cũ thành 660.000đ |
| BG15 | C không chọn vẫn nằm trong giỏ | C không tham gia ngưỡng, phân bổ hoặc giữ của Q A/B |
| BG16 | Phản hồi E cũ tới sau khi màn hình nhận Q18 | Không ghi đè Q18 hoặc gắn đồng ý Q18 vào kết quả E |
| BG17 | I17 có O17 đúng hạn, gửi lại 09:07 sau hạn Q | Trả O17/trạng thái cùng I17; không tạo đơn giá mới |
| BG18 | Cùng I17 nhưng đổi lượng hoặc Q | Xung đột nội dung; không giữ thêm hoặc cập nhật ngầm O17 |
| BG19 | Kết quả I17 chưa rõ sau mất kết nối | Đối chiếu I17; không khẳng định thất bại rồi tạo I mới song song |
| BG20 | O17 thu đủ 09:08, tác vụ đến hạn 09:14 | Không giải phóng lượng đã chuyển phục vụ; không làm đơn mất giá đã chốt |
| BG21 | Ca chính đã giao đủ, nhận trả B hợp lệ và tiền hoàn đang chờ | Duyệt 360.000đ một lần, khoản đang chờ chiếm đúng hạn mức |
| BG22 | Kết quả hoàn B thành công đến hai lần | Tổng hoàn 360.000đ, ròng 570.000đ; không tăng tồn bán được chỉ vì hoàn |
| BG23 | Nhánh hết giữ hợp lệ, thiếu B, không tiếp tục, thực thu muộn 930.000đ | Một khoản thu và một nghĩa vụ hoàn toàn bộ; không tự hồi sinh Q hay cướp nguồn |
| BG24 | Q có H hoặc có COD ở một chính sách khác | Kiểm thử theo hợp đồng riêng; không suy hạn, quyền và khoản hoàn từ mô hình mẫu |

Ma trận không thay cho dữ liệu kiểm thử chi tiết. Mỗi ca cần mốc, định danh, trạng thái ban đầu và đầu ra đủ đối chiếu. “Hệ thống xử lý đúng” không đủ: cần biết O nào, giữ bao nhiêu, Q nào, số thực thu, số đang hoàn và số đã hoàn.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả có thể quan sát | Cách sửa yêu cầu |
|---|---|---|
| Cứ tính thành công là ghi “đã chốt” | E thiếu phí vẫn được dùng như số phải trả cuối | Tách tình trạng tính, phạm vi tiền và quyền sử dụng |
| Dùng thời điểm tính làm cam kết bảo lưu ngầm | Khách không biết con số còn dùng được đến khi nào | Phát hành Q với hợp đồng hoặc ghi rõ chỉ dự kiến |
| Mỗi lần xem kéo dài thêm năm phút | Báo giá không bao giờ hết hạn thực tế | Giữ mốc phát hành/đích; gia hạn là quyết định có điều kiện |
| Q còn hạn đồng nghĩa đã giữ hàng | Hai khách cùng được hứa món cuối | Nêu rõ H có hay không, kiểm tra và chuyển lượng đúng tại chấp nhận |
| Đọc tồn trước rồi coi giữ sau chắc chắn thành công | Nguồn thay đổi giữa hai bước, đơn nhận vượt lượng | Chỉ báo thành công khi cam kết nguồn đã có kết quả đủ |
| Chỉ so sánh tổng cũ với tổng mới | Cùng tổng nhưng tiền hoàn từng món hoặc lịch giao đổi | So sánh tập mua, phân bổ, quyền và điều kiện liên quan |
| Giữ tổng nhưng âm thầm bỏ mã, đổi hàng hoặc lượng | Đồng ý của khách không khớp nghĩa vụ nhận | Xin đồng ý đúng bản và không che thay đổi bằng tổng |
| Cho Q17 dùng với lượng hoặc nhà bán mới | Lấy mức giảm của tập lớn cho tập nhỏ | Định nghĩa dấu vết đầu vào và sự kiện cần phát hành lại |
| Tất cả hạn dùng chung một đồng hồ | Q hết hạn làm O đã thu tiền bị giải phóng | Tách hạn Q, giữ nguồn và chờ thu theo mức cam kết |
| Gửi lại sau hạn luôn báo hết hạn | Khách đã có đơn lại đặt thêm một đơn | Xác định kết quả I trước khi xét như lần đặt mới |
| Không rõ thanh toán được coi là chưa thanh toán | Giải phóng sớm, rồi không biết xử lý tiền đã nhận | Nêu trạng thái chưa rõ và căn cứ kết luận/đối chiếu |
| Hoàn theo giá hiện tại của A/B | Trả B của O17 sai với 360.000đ đã phân bổ | Dùng lịch sử O và chính sách điều chỉnh có căn cứ |
| Đang hoàn được tính như chưa dùng quyền hoàn | Hai nhân viên tạo hai khoản cho cùng B | Giữ hạn mức của khoản đang chờ và liên kết nghĩa vụ |
| Nhận tiền muộn tự khôi phục Q hoặc tồn | Lấy lại hàng của người khác, giao thiếu hoặc thu vượt | Giải quyết nhánh không tiếp tục bằng sổ tiền, không sửa ngược cam kết |

## Bài thực hành

Mỗi bài dưới là một ca độc lập. Hãy tự viết kết quả trước khi mở đáp án. Không mang tồn, tiền hoặc lượt ưu đãi từ G17 sang bài tập.

### Bài 1. Phân loại đúng bản đang được phép sử dụng

Giỏ H có hai dòng được chọn. E1 tính 520.000đ lúc 15:00 nhưng chưa có địa chỉ giao. Q1 phát hành 15:02, có hiệu lực [15:02,15:07), tổng 550.000đ gồm phí 30.000đ; chỉ bảo lưu tiền cho tập và phương án đã nêu, chưa giữ hàng. Một bản tạm tính E2 tới màn hình lúc 15:04 do một yêu cầu cũ, dùng tập mua trước Q1 và tổng 520.000đ. Khách không sửa Q1. Lúc 15:06, món cuối bị người khác giữ. Chưa có yêu cầu đặt nào thành công.

1. E1, Q1, E2 khác nhau ở quyền sử dụng và phạm vi nào?
2. E2 đến sau có được thay Q1 vì “mới nhất trên màn hình” không?
3. Lúc 15:06, Q1 còn hạn có cho phép cửa hàng nhận đơn đủ không? Nêu lựa chọn dành cho khách.
4. Nếu chỉ tải lại trang lúc 15:05, hạn Q1 có thành 15:10 không? Đúng 15:07 còn được đặt mới theo Q1 không?

<details>
<summary>Đáp án đối chiếu bài 1</summary>

1. E1 chưa đủ tổng vì thiếu bối cảnh phí, chỉ dùng xem phần đã tính; E2 cũng là kết quả tạm theo tập cũ, không tự sinh quyền bảo lưu. Q1 là bản có hợp đồng rõ, tổng 550.000đ cho tập và phương án xác định, nhưng không bảo đảm tồn. Thứ tự đến màn hình không thay cho thứ tự phiên bản hoặc hiệu lực.
2. Không. E2 phải được nhận diện là kết quả của đầu vào khác/cũ. Nó không xóa sự đồng ý với Q1 hoặc đổi tổng 550.000đ thành 520.000đ.
3. Q1 còn trong khoảng nhưng thiếu điều kiện nguồn lực. Không được hứa đủ hoặc bỏ món âm thầm. Thông báo món thiếu, cho khách sửa tập/cách nhận để lấy Q khác nếu có phương án, chờ hoặc dừng. Không mặc định đã giữ món từ 15:02.
4. Không. Tải lại không phát hành gia hạn. Q1 kết thúc quyền dùng mới đúng 15:07 theo biên nửa mở; việc gia hạn nếu có phải là quyết định mới theo chính sách và điều kiện được công bố.

</details>

### Bài 2. Từ giá bảo lưu sang báo giá mới và một khoản hoàn

Giỏ J chọn P:2 giá 240.000đ/chiếc và R:1 giá 320.000đ; S:1 giá 200.000đ không chọn. M80 giảm 80.000đ khi tiền P/R trước mã từ 750.000đ; phân bổ theo tỷ trọng từng đơn vị, phần nguyên rồi phần dư lớn nhất. Phí 25.000đ. Q2 có hiệu lực [14:00,14:05), giữ tiền đúng tập/phương án nhưng chưa giữ tồn hoặc lượt mã. Tại 14:03, P đổi thành 250.000đ; Q2 cũ vẫn còn quyền dùng đúng phạm vi. Khách chưa đặt cho tới 14:06, khi Q3 được phát hành theo giá mới; giả định nguồn và lượt mã đủ, khách đồng ý và đơn được chấp nhận, thu/giao đủ. Sau đó một P được nhận trả, bảo lưu các món giữ, phí không hoàn, không thu hồi M80.

1. Tính phân bổ của Q2 và tổng có phí. S có giúp đủ ngưỡng không?
2. Tại 14:03, Q2 có buộc tự tăng theo giá mới không? Tại 14:06 còn được dùng Q2 để đặt mới không?
3. Tính phân bổ Q3 đến đồng, tổng phải trả và tiền hàng hoàn cho một P.
4. Khi hoàn một P đã thành công, số tiền ròng là bao nhiêu? Nếu thông báo thành công đến hai lần, có ghi thêm lần hoàn nữa không?

<details>
<summary>Đáp án đối chiếu bài 2</summary>

1. P tổng 480.000đ, R 320.000đ, nền 800.000đ; S không chọn nên không tham gia. P nhận giảm tổng 48.000đ, mỗi P 24.000đ; R giảm 32.000đ. Tiền ròng hai P 432.000đ và R 288.000đ, tổng hàng 720.000đ; cộng phí là 745.000đ.
2. Không tự tăng lúc 14:03 vì Q2 bảo lưu đúng nội dung và vẫn trong hạn, còn các điều kiện chưa bảo đảm sẽ xét khi chấp nhận. Lúc 14:06 Q2 đã hết quyền dùng đặt mới; cần Q3 và sự đồng ý phù hợp, không tự thu giá mới bằng đồng ý Q2.
3. Nền Q3 là 820.000đ, vẫn đủ M80. Phần giảm lý tưởng mỗi P là 24.390,2439…đ, R là 31.219,5121…đ. Phần nguyên cộng 79.999đ; R nhận 1đ dư. Mỗi P giảm 24.390đ, ròng 225.610đ; R giảm 31.220đ, ròng 288.780đ. Tổng hàng 740.000đ, có phí là 765.000đ. Một P được hoàn 225.610đ, không lấy 216.000đ của Q2 hoặc 250.000đ giá trước mã.
4. Ròng 765.000 − 225.610 = 539.390đ = P còn 225.610 + R 288.780 + phí 25.000. Chỉ một nghĩa vụ và một khoản hoàn cho đơn vị được nhận trả; thông báo lặp không phát sinh hoàn thứ hai hay quyết định nhập hàng bán mới.

</details>

### Bài 3. Đặc tả mốc hết hạn, ý định lặp và tiền đến muộn

Kịch bản độc lập T: Q7 tổng 680.000đ cho X:1/Y:1 và phí, hiệu lực [10:00,10:05), chưa giữ nguồn. Cửa hàng chấp nhận I7 đúng 10:04:30 thành O7, giữ X/Y và quyền cần thiết đến trước 10:14:30 trong khi chờ thu. Giá và phân bổ O7 đã cố định. Trình duyệt mất phản hồi; khách gửi lại I7 lúc 10:06. Chính sách không tự tạo đơn thay thế.

Xét hai nhánh độc lập:

- Nhánh A: tiền đủ thành công 10:08, hàng chuyển sang phục vụ, sau đó giao đủ.
- Nhánh B: chưa thu, có đủ căn cứ hủy/hết giữ hợp lệ đúng 10:14:30, Y được chấp nhận cho khách khác; không tiếp tục O7. Khoản thực thu muộn 680.000đ đến 10:16 và cùng thông báo thu đến lại.

1. Kết quả gửi lại I7 lúc 10:06 có phụ thuộc Q7 đã hết hạn không? Nếu khách thay Y bằng Z nhưng giữ I7, xử lý thế nào?
2. Viết kết quả của tác vụ hạn cũ 10:14:30 ở nhánh A.
3. Ở nhánh B, mô tả tiền đã thu, khoản phải hoàn, khoản đang hoàn và điều không được làm với Y.
4. Viết ít nhất bốn tiêu chí Given–When–Then bao phủ: kết quả chưa rõ, gửi lại đã thành công, xung đột nội dung, thông báo hoàn lặp. Mỗi tiêu chí phải nêu đối tượng và con số hoặc trạng thái có thể quan sát.

<details>
<summary>Đáp án đối chiếu bài 3</summary>

1. I7 đã có O7 được chấp nhận đúng hạn nên trả O7/trạng thái hiện tại, không xét như đặt mới sau 10:05. Cùng I7 đổi Y sang Z là xung đột nội dung; không sửa O7 hoặc giữ thêm Z. Một quyết định mua khác phải đi theo quy trình thay đổi/ý định mới có căn cứ, không dùng để né kết quả cũ.
2. O7 đã thu đủ và chuyển phục vụ; tác vụ hết chờ thu cũ không giải phóng X/Y, không làm mất O7 và không định giá theo Q mới. Hạn Q7 hết trước đó cũng không thay đổi lịch sử tiền của O7.
3. Ghi một khoản thu thực tế 680.000đ và một nghĩa vụ hoàn toàn bộ 680.000đ. Khi mới gửi hoàn, thành công hoàn vẫn 0đ và đang chờ 680.000đ; hạn mức khả dụng cho lần hoàn trùng là 0đ. Khi xác nhận hoàn thành công thì thành công 680.000đ, đang chờ 0đ, ròng 0đ. Không hồi sinh Q7/O7 để lấy Y của khách khác, không tự thay Z hoặc ghi đã hoàn chỉ vì đã gửi lệnh.
4. Bộ tiêu chí có thể gồm: (a) Given I7 chưa rõ sau mất phản hồi, When khách gửi lại, Then trả trạng thái chưa rõ và đối chiếu cùng I7, không có O thứ hai; (b) Given I7 đã có O7, When gửi lại 10:06, Then trả đúng O7 và chỉ một lần X:1/Y:1; (c) Given I7 có nội dung X/Y, When gửi X/Z cùng khóa, Then xung đột và không giữ Z; (d) Given một khoản hoàn 680.000đ đang chờ ở nhánh B, When hai thông báo thành công cùng giao dịch tới, Then tổng hoàn 680.000đ, chờ 0đ, ròng 0đ một lần. Các nhánh thu thành công và hết giữ không được cộng vào cùng một sổ.

</details>

### Bài 4. Thiết kế báo giá thay thế cùng tổng nhưng khác quyền hoàn

Ca V90 độc lập, các mốc UTC+7 cùng ngày. Khách chọn P:2 giá 150.000đ/chiếc, Q:1 giá 200.000đ; R:1 giá 100.000đ vẫn lưu nhưng không chọn. D50 giảm 50.000đ khi tiền P/Q trước mã từ 480.000đ, phân bổ theo tỷ trọng từng đơn vị, phần nguyên rồi phần dư lớn nhất, hòa theo P-U1/P-U2/Q-U1. Phí 20.000đ. Báo giá Q90 có hiệu lực [16:00,16:05), bảo lưu các lớp tiền của đúng tập trên nhưng không giữ tồn/lượt.

16:03 phát hành xong bản thay thế Q91, hiệu lực [16:03,16:08), với P 160.000đ và Q 180.000đ. Chính sách công bố: Q90 mất quyền dùng mới ngay khi Q91 thay thế được phát hành xong; không gia hạn khi xem lại. Một tab cũ gửi I90 tham chiếu Q90 lúc 16:04 và nhận kết quả cuối là không chấp nhận. Khách xem, đồng ý Q91 rồi dùng ý định mới I91; đủ nguồn/lượt, cửa hàng chấp nhận lúc 16:07:59 thành O91. Cửa sổ chờ thu/giữ mười phút tính từ chấp nhận; thu đủ thành công 16:10 rồi giao đủ. Chính sách trả bảo lưu tiền các món giữ, không thu hồi D50, không hoàn phí đã thực hiện.

Sau giao, R-P1 chấp nhận trả P-U1 và gửi một khoản hoàn đang chờ. Hồ sơ R-Q1 riêng nhận trả Q-U1 đủ điều kiện và cũng gửi hoàn; R-P1 sau đó thành công trong khi R-Q1 vẫn chưa rõ kết quả.

1. Lập phân bổ từng đơn vị và tổng Q90/Q91; R có tham gia không? Chỉ ra vì sao tổng có thể không đổi nhưng sự đồng ý không dùng chung.
2. Đặc tả kết quả I90 lúc 16:04, điều kiện cho I91 và mốc hết chờ thu O91. Đúng 16:08, một I mới chưa có O được dùng Q91 không? Gửi lại I91 cùng nội dung lúc 16:09 khác gì?
3. Tính quyền hoàn từng hồ sơ, tổng đang chờ trước khi khoản nào thành công; sau R-P1 thành công tính S, P và tiền đang thực giữ. Khoản R-Q1 chưa rõ có được gửi một nghĩa vụ mới để “thử lại” không?
4. Khi cả hai khoản thành công, tính tổng hoàn và tiền ròng; nêu kết quả khi mỗi thông báo thành công lại tới hai lần hoặc một hồ sơ khác nhắm lại cùng P-U1.
5. Viết bốn GWT kiểm chứng: thay thế Q còn hạn, gửi lại sau hạn Q, hai nghĩa vụ hoàn khác nhau và một khoản hoàn trùng. Mỗi ca cần đầu ra theo đúng Q/I/O hoặc S/P, không chỉ ghi “xử lý đúng”.

<details>
<summary>Đáp án đối chiếu bài 4</summary>

1. Q90: nền 500.000đ, D50 bằng 10%; mỗi P giảm 15.000đ còn 135.000đ, Q giảm 20.000đ còn 180.000đ. Q91 vẫn có nền 500.000đ; mỗi P giảm 16.000đ còn 144.000đ, Q giảm 18.000đ còn 162.000đ. Cả hai có hàng ròng 450.000đ, cộng phí bằng 470.000đ; R không chọn không góp ngưỡng hay tiền. Q91 làm quyền hoàn P tăng 9.000đ/chiếc, Q giảm 18.000đ; tổng không đổi không đủ để tái sử dụng chấp thuận Q90.
2. Q90 đã bị thay thế lúc 16:03 nên I90 16:04 không được chấp nhận mới dù chưa tới đích 16:05; trả lý do và bản Q91, chưa thu/giữ. I91 là ý định mới có căn cứ vì I90 đã có kết quả từ chối xác định và khách đồng ý đúng Q91; không tạo I91 chỉ do I90 chưa rõ. O91 được nhận 16:07:59, hạn chờ thu 16:17:59; thu 16:10 hợp lệ và chuyển phục vụ, tác vụ hạn cũ không giải phóng. Đúng 16:08, I mới không có O không được dùng Q91 để nhận mới; gửi lại I91 16:09 trả O91/trạng thái cũ, không tạo đơn khác.
3. R-P1 có 144.000đ, R-Q1 có 162.000đ. Khi cả hai đã gửi và chưa có khoản nào thành công: S=0đ/P=306.000đ, thực thu 470.000đ và thực giữ 470.000đ. Sau R-P1 thành công: S=144.000đ/P=162.000đ; thực giữ 326.000đ. Tiền phải giữ sau khi quyết toán cả hai chỉ còn 164.000đ, nhưng chưa được báo đã hoàn 306.000đ. R-Q1 chưa rõ vẫn dành 162.000đ; đối chiếu cùng nghĩa vụ và giao dịch, không mở một nghĩa vụ hoàn khác cho Q-U1.
4. Cuối cùng S=306.000đ/P=0đ, ròng 470.000−306.000=164.000đ, bằng P-U2 144.000đ cộng phí 20.000đ. Thông báo lặp không tăng S thêm; hồ sơ mới nhắm lại P-U1 không có lượng/quyền hoàn còn lại. Việc nhận P/Q về không tự làm tăng nguồn bán trước kiểm tra, cũng không tự phục hồi lượt D50 trái chính sách.
5. Bộ GWT mẫu: (a) Given Q90 bị thay thế 16:03, When I90/Q90 tới 16:04, Then không O/không giữ và chỉ ra Q91 cần đồng ý; (b) Given I91 đã thành O91 16:07:59, When gửi lại 16:09, Then cùng O91 470.000đ và chỉ một lần P:2/Q:1; (c) Given R-P1/R-Q1 hợp lệ trên hai đơn vị khác nhau, When hai lệnh cùng chờ, Then S=0/P=306.000đ, sau khoản P thành công S=144.000/P=162.000đ; (d) Given P-U1 đã có quyền 144.000đ đang chờ hoặc đã thành công, When hồ sơ khác nhắm cùng đơn vị, Then không cấp thêm và không tăng tổng hoàn. GWT có thể dùng mã khác nếu giữ các điều kiện và số liệu ấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao trạng thái tính thành công không đủ để ghi “giá cuối cùng đã được bảo đảm”?
2. Một Q chưa bị thay thế và còn trong hạn nhưng không có H có bảo đảm khách mua được món cuối không?
3. Vì sao bản mới nhất theo thứ tự nhận phản hồi có thể không phải bản được phép dùng?
4. Hết quyền dùng Q để nhận mới khác gì với việc một đơn tham chiếu Q không còn hiệu lực?
5. Tại sao phải nhận diện cùng ý định và so nội dung trước khi coi lần gửi lại là đặt mới?
6. Một khoản hoàn đang xử lý phải được nhìn khác tiền đã hoàn thế nào, và tại sao điều đó không cho phép cấp thêm cùng quyền hoàn?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Phép tính chỉ phản ánh đầu vào và dữ kiện đã dùng, có thể thiếu phí hoặc không bảo lưu gì. Muốn hứa sử dụng phải chỉ rõ phạm vi, chủ thể, khoảng và các điều kiện còn kiểm tra, không suy từ việc cộng tổng thành công.
2. Không. Q bảo lưu tiền theo điều kiện không tự dành hàng hay lượt; bước nhận đơn phải thực sự cam kết đủ nguồn. Khi thiếu, cần lý do và lựa chọn hợp lệ, không âm thầm bỏ món để giữ tổng.
3. Một phản hồi tạm từ yêu cầu cũ có thể tới muộn hơn Q đã phát hành. So sánh đầu vào, định danh bản, phạm vi và quan hệ thay thế mới cho biết quyền dùng, còn thứ tự tới chỉ là diễn biến truyền tin.
4. Q hết hạn ngăn chấp nhận mới theo Q, không xóa O được nhận hợp lệ trước đó. Thu, giao và hoàn tiếp tục theo lịch sử O cùng chính sách riêng; cũng không lấy hạn Q thay mọi hạn chờ thu/giữ.
5. Nếu I cũ đã thành O thì gửi lại là đọc kết quả, không tạo nghĩa vụ lần nữa; nếu I còn chưa rõ thì phải đối chiếu. So nội dung còn ngăn dùng cùng khóa để đổi Q hoặc lượng rồi sửa ngầm giao dịch đã nhận.
6. Đang xử lý chưa là tiền thực trả nên S và tiền ròng thực tế chưa đổi; tuy vậy quyền ấy đã được dành cho nghĩa vụ đang chờ. Cấp lại sẽ tạo hai khoản trên cùng đơn vị; cần đối chiếu kết quả cũ, không diễn giải “chưa thấy tiền về” thành quyền hoàn mới.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt E thiếu dữ kiện, E đủ kết quả và Q có hợp đồng; nhãn tiền không hứa ngoài phạm vi đã tính.
- [ ] Ghi đủ chủ thể, dòng/đơn vị, lượng chọn, nhà bán và phương án giao của Q; dòng không chọn không góp ngưỡng.
- [ ] Công bố chính xác lớp tiền được bảo lưu và nguồn hàng/lượt/điểm/quà chưa được giữ, không đánh đồng còn hạn với đủ nguồn.
- [ ] Thử tại đầu, ngay trước và đúng đích khoảng hiệu lực, cùng múi giờ và đúng mốc quyết định đã chọn.
- [ ] Kiểm chứng xem lại không gia hạn; bản thay thế thu hồi bản cũ đúng mốc công bố và không dùng chấp thuận cũ cho bản mới.
- [ ] So sánh thay đổi theo từng đơn vị và điều kiện, kể cả hai bản cùng tổng nhưng khác phân bổ hoặc nơi giao.
- [ ] Tổng phân bổ giảm khớp khoản giảm; phần dư theo định danh ổn định; hoàn dùng đúng bản O chứ không dùng E/Q mới.
- [ ] Tranh món cuối hoặc lượt cuối chỉ cho phép cam kết lượng/quyền thực sự đủ; không nhận thiếu hoặc tự thay hàng.
- [ ] Gửi lại cùng I/cùng nội dung trả cùng kết quả; đổi nội dung là xung đột; chưa rõ không dẫn tới I thử lại song song.
- [ ] Tách hạn Q với hạn giữ/chờ thu; O thu đủ chuyển phục vụ không bị tác vụ chờ thu cũ giải phóng.
- [ ] Theo dõi riêng nghĩa vụ phải hoàn, khoản chờ và khoản thành công; một đơn vị không được cấp hoàn trùng, kể cả hai nhân viên xử lý.
- [ ] Kiểm chứng ca O17 thu 930.000đ/hoàn B 360.000đ/ròng 570.000đ; nhánh tiền muộn không tiếp tục hoàn toàn bộ, không lấy hàng đã thuộc người khác.

## Ghi nhớ

Cốt lõi của bài là làm cho từng con số mang đúng mức cam kết. Kết quả tạm tính giúp khách hiểu giỏ; báo giá còn hiệu lực giúp khách ra quyết định trong một phạm vi được công bố; đơn đã chấp nhận lưu lời hứa để thu, giao và hoàn chính xác. Chỉ khi ba tầng ấy được phân biệt, hệ thống mới có thể giải thích nhất quán cả lúc giá đổi, món cuối hết và cùng một yêu cầu quay lại nhiều lần.

## Tài liệu tham khảo

Các nguồn sau minh họa cơ chế ở sản phẩm cụ thể để đối chiếu câu hỏi thiết kế; không thay thế chính sách giả định của bài, không suy rằng mọi nền tảng có cùng thời hạn hay cách giữ.

1. [commercetools — Carts and Orders APIs overview](https://docs.commercetools.com/api/carts-orders-apis-overview). Tra các mục cập nhật/tính lại và đóng băng giỏ để so sánh phần giá, giảm và phí có thể được bảo lưu theo chiến lược, thay vì coi mọi kết quả tính là bất biến.
2. [Shopify Help Center — Creating draft orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/create-orders/create-draft). Tra riêng khóa giá sản phẩm và dành tồn trong đơn nháp, dùng để nhận diện hai mức bảo đảm khác nhau: giữ giá không tự là đã giữ hàng.
3. [Adobe Commerce — Negotiate a quote](https://experienceleague.adobe.com/en/docs/commerce-admin/b2b/quotes/quote-price-negotiation). Tra thời hạn báo giá, thay đổi lượng và cập nhật giá để lập câu hỏi về bản nội dung được khách xem, hiệu lực và điều kiện cần xét lại.

