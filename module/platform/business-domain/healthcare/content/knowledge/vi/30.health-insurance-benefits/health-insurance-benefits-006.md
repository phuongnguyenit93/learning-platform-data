# Phân biệt mức dự kiến chi trả với phản hồi chấp nhận cuối cùng

> **Trọng tâm bài học:** Phân biệt mức dự kiến, mức được bên bảo hiểm chấp nhận cuối cùng trong một phạm vi và khoản đã nhận có bằng chứng phân bổ. **Nguyên tắc cốt lõi:** Dự kiến không thay quyết định, quyết định không thay thanh toán; chênh lệch chưa xác định trách nhiệm phải tiếp tục hiện là chờ làm rõ, không tự động chuyển cho người bệnh.

## Mục tiêu học tập

- Phân loại một bằng chứng vào lớp dự kiến, phản hồi có thẩm quyền hoặc thanh toán được xác nhận; nêu điều kiện để dùng con số của lớp đó.
- Xác định đúng hồ sơ, lịch hẹn, lượt khám, dòng dịch vụ và phiên bản phí mà mỗi phản hồi bao phủ.
- Tính riêng chênh lệch dự kiến, phân bổ trách nhiệm và phần còn chờ nhận trên cùng phạm vi đã đủ bằng chứng.
- Thiết kế nhãn cho dữ kiện chưa biết, kết luận một phần và số bằng không đã được xác nhận mà không đánh đồng chúng.
- Viết tiêu chí kiểm chứng cho phản hồi lặp, sai phiên bản, hủy dịch vụ đã thu và điều chỉnh kết quả có lưu vết.
- Kiểm tra giới hạn truy cập và việc truy nguyên từng số trên màn hình về đúng nguồn, vai trò xác nhận và phiên bản.

## 1. Vấn đề vận hành cần giải quyết

Tại cơ sở y tế, quầy tiếp nhận có thể thấy mức dự kiến do hệ thống tính, bộ phận quyền lợi thấy một phản hồi của bên bảo hiểm, còn bộ phận đối soát thấy khoản tiền đã ghi nhận. Nếu cả ba màn hình cùng gọi các con số đó là “bảo hiểm chi trả”, nhân viên có thể hứa sai với người bệnh, đóng chênh lệch quá sớm hoặc ghi nhận đã thu khi chưa có bằng chứng.

Bài học tập trung vào việc phân tích ba lớp thông tin hành chính:

1. **Dự kiến:** kết quả mô phỏng trên một phạm vi dịch vụ và một bộ giả định đã biết.
2. **Chấp nhận cuối cùng trong phạm vi xác định:** phản hồi có thẩm quyền của bên chi trả đối với đúng đối tượng, dòng dịch vụ và phiên bản được xét.
3. **Thanh toán đã xác nhận và đối soát:** khoản thực tế đã được xác nhận, có phân bổ rõ cho phạm vi cần theo dõi.

Toàn bộ mã, dịch vụ, số tiền và bằng chứng dưới đây đều giả lập. Các quy tắc là hợp đồng của mô hình học tập, không mô tả quy định bảo hiểm, quyền lợi thực tế hay nghĩa vụ pháp lý. Bài không hướng dẫn lập hoặc gửi hồ sơ bảo hiểm, chuyển tiền, chẩn đoán hay điều trị và không đưa ra tư vấn pháp lý hoặc tài chính.

## 2. Tách loại bằng chứng trước khi so sánh số tiền

### 2.1. Dự kiến chi trả

Dự kiến là kết quả tính thử dựa trên những dữ liệu đang có, chẳng hạn tập dịch vụ dự kiến, phiên bản giá giả lập, dữ liệu quyền lợi đầu vào và giả định phân bổ. Dự kiến có thể đến từ bộ mô phỏng nội bộ hoặc một nguồn dự tính được xác định rõ. Dù đến từ đâu, mức dự kiến vẫn cần nhãn về tính chất và giới hạn sử dụng.

Một bản dự kiến có ích phải trả lời được:

- Đang tính cho lịch hẹn, lượt khám hay tập dòng dịch vụ nào?
- Căn cứ vào phiên bản dữ liệu nào và tính tại mốc nào?
- Dòng nào chưa đủ dữ liệu, giả định nào chưa được kiểm chứng?
- Khi có thay đổi, bản dự kiến này còn phù hợp không?

Nếu chưa có phản hồi cuối cùng, hệ thống phải thể hiện “chưa có số chấp nhận cuối cùng”, thay vì lấy số dự kiến điền vào ô chấp nhận. Nếu chưa biết một số tiền, dùng trạng thái thiếu/chờ xác định; số `0` chỉ dùng khi đã có căn cứ xác nhận bằng không.

### 2.2. Phản hồi chấp nhận cuối cùng trong phạm vi

Trong mô hình này, phản hồi cuối cùng là một bằng chứng đã được xác thực nguồn, được phân loại đúng mục đích và được xác nhận là kết luận xử lý đối với **phạm vi, phiên bản cụ thể** của bên chi trả. Cần biết phản hồi nói về việc gì trước khi dùng số tiền trong đó.

“Nhận thành công”, “xử lý xong”, “có thông tin quyền lợi” và “chấp nhận số tiền cuối cùng” là các ý nghĩa khác nhau. Một thông báo kỹ thuật thành công không tự xác nhận mức được bên bảo hiểm chịu. Một phản hồi về tình trạng quyền lợi cũng không tự quyết định toàn bộ chi phí của lượt khám.

Từ “cuối cùng” ở đây giới hạn theo phạm vi đã xét, không có nghĩa mọi dịch vụ trong tương lai đều được chấp nhận hoặc quyết định không bao giờ có thể được điều chỉnh. Khi có bằng chứng thay thế hợp lệ, phải giữ bản cũ và quan hệ thay thế, không sửa âm thầm lịch sử.

### 2.3. Thanh toán đã xác nhận và đối soát

Số tiền đã được chấp nhận là căn cứ theo dõi trách nhiệm của bên chi trả trong mô hình. Để hiển thị “đã nhận”, cần bằng chứng thanh toán thực tế đã được xác nhận và phần phân bổ cho đúng phạm vi. Thông báo dự định thanh toán, trạng thái đã chấp nhận hoặc một tổng tiền chưa xác định dòng phân bổ đều chưa đủ để kết luận một dòng dịch vụ đã được thanh toán.

Bài học chỉ xem bằng chứng thanh toán như dữ liệu đầu vào để đối soát. Không mô tả thao tác chuyển, nhận hoặc hoàn tiền thực tế.

### 2.4. Bảng phân biệt

| Tiêu chí | Dự kiến | Chấp nhận cuối cùng trong phạm vi | Thanh toán đã xác nhận, đã phân bổ |
|---|---|---|---|
| Câu hỏi chính | Nếu các giả định hiện tại đúng, dự tính mỗi bên chịu bao nhiêu? | Bên chi trả đã kết luận chịu bao nhiêu đối với phạm vi này? | Đã xác nhận nhận bao nhiêu và phân bổ vào đâu? |
| Bằng chứng nền | Bản mô phỏng và dữ liệu đầu vào | Phản hồi có thẩm quyền, đúng mục đích và phiên bản | Bằng chứng xác nhận thực tế và bản phân bổ được kiểm tra |
| Có thể chưa có? | Có | Có, khi còn chờ phản hồi | Có, dù đã có mức chấp nhận |
| Có thể thay thế nhau? | Không được dùng thay mức chấp nhận | Không được dùng thay số thực nhận | Không dùng để suy ngược toàn bộ mức chấp nhận |
| Nhãn phù hợp | “Dự kiến, chưa chốt” | “Đã chấp nhận theo phản hồi …, phạm vi …” | “Đã nhận và đối soát cho phạm vi …” |
| Điều cần lưu thêm | Giả định, đầu vào, thời điểm tính | Nguồn, phạm vi, kết luận, quan hệ phiên bản | Tham chiếu xác nhận, số phân bổ, phần chưa khớp |

Đối chiếu về mặt mô hình thông tin, HL7 FHIR R4 phân biệt phản hồi quyền lợi trong `CoverageEligibilityResponse` với kết quả xét xử lý trong `ClaimResponse`. Đây là sự phân biệt mục đích thông tin, không phải quy tắc chấp nhận bảo hiểm cho tình huống trong bài. [CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html), [ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html).

HL7 cũng nêu `ClaimResponse` không thể hiện rằng thanh toán đã xảy ra; `PaymentReconciliation` phục vụ liên kết khoản thanh toán với các khoản cần đối soát. Vì vậy, không nên gắn nhãn “đã thu” chỉ từ một phản hồi chấp nhận. [PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html).

## 3. Xác định đúng đối tượng và phạm vi được xét

Trong vận hành cơ sở y tế, cùng một người bệnh có thể có nhiều lịch hẹn, nhiều lượt khám và nhiều dòng dịch vụ. Không thể lấy mã hồ sơ người bệnh làm khóa duy nhất cho mọi dự kiến hoặc phản hồi.

| Đối tượng | Ý nghĩa trong bài | Vì sao phải phân biệt |
|---|---|---|
| Hồ sơ người bệnh | Định danh hành chính của một chủ thể trong hệ thống | Một hồ sơ có nhiều lượt; gộp hồ sơ trùng không làm phát sinh thêm quyền lợi hay tiền |
| Lịch hẹn | Một kế hoạch sắp xếp thời gian và nguồn lực | Lịch bị trùng hoặc bị hủy chưa chứng minh có dịch vụ đã thực hiện |
| Lượt khám | Một đợt tiếp nhận và xử lý công việc cụ thể | Là ngữ cảnh liên kết nhiều đối tượng, không thay cho từng dòng dịch vụ |
| Chỉ định/dòng dịch vụ | Công việc được yêu cầu và dòng có thể liên quan đến phí | Phản hồi có thể chỉ bao phủ một phần các dòng của cùng lượt |
| Kết quả | Đầu ra của dịch vụ, có phiên bản và trạng thái phát hành | Có kết quả không đồng nghĩa được bảo hiểm chấp nhận; sửa kết quả không tự đổi trách nhiệm viện phí |
| Bản chụp phạm vi phí | Tập dòng, số lượng, giá trị và trạng thái tại một phiên bản | Là mốc so sánh chung giữa dự kiến, phản hồi và phân bổ |

Mọi mã minh họa đều là mã mờ được tạo riêng, không chứa tên, số thẻ, số điện thoại hoặc thông tin nhận dạng thực. Trong ca chính:

- Hồ sơ người bệnh: `Q7M2`.
- Lịch hẹn: `K4R9`; lượt khám: `H8V3`.
- Bản chụp phạm vi phí: `N5C8`, phiên bản `v1`.
- Ba dòng dịch vụ: `T6W2`, `B9L4`, `R3F7`.

Một phản hồi tham chiếu `N5C8/v1` chỉ được dùng cho các dòng thuộc phạm vi phản hồi. Nếu sau đó xuất hiện `N5C8/v2`, không gán lại phản hồi cũ cho bản mới chỉ vì cùng lượt khám hoặc tổng tiền tình cờ bằng nhau.

## 4. Dữ liệu nghiệp vụ tối thiểu để truy nguyên

Đây là mô hình dữ liệu khái niệm cho bài tập, không phải cấu trúc hồ sơ thật hoặc bản ánh xạ triển khai FHIR.

### 4.1. Bản dự kiến

Cần lưu mã bản dự kiến, bản chụp phí và phiên bản, các dòng được tính, nguồn dữ liệu đầu vào, nhãn bộ giả định, giá trị dự kiến của từng bên, phần chưa tính được, mốc tạo và trạng thái còn phù hợp/hết phù hợp.

Không chỉ lưu một cột “tỷ lệ bảo hiểm”. Một giá trị tổng không nói được dòng nào đã thay đổi hoặc vì sao dự kiến không còn áp dụng.

### 4.2. Bằng chứng phản hồi

Cần lưu mã phản hồi, nguồn có thẩm quyền đã được kiểm tra, tham chiếu phạm vi và phiên bản, mục đích phản hồi, kết quả xử lý, mức độ kết luận theo phạm vi, giá trị được chấp nhận ở từng dòng, các phần không được chấp nhận hoặc chưa kết luận, mốc phát hành, mốc tiếp nhận và quan hệ thay thế nếu có.

Ba thuộc tính sau cần được hiểu riêng:

- **Xử lý thông điệp:** đã tiếp nhận, lỗi hoặc xử lý xong.
- **Kết luận nghiệp vụ:** dự tính, tạm thời hoặc cuối cùng đối với phạm vi xác định.
- **Kết quả tiền:** số được chấp nhận, phần không được chấp nhận, phần còn chờ nếu có.

Tên trạng thái trong một hệ thống bên ngoài chỉ là dữ liệu đầu vào. BA phải làm rõ ý nghĩa của trạng thái theo thỏa thuận nghiệp vụ trước khi coi nó là căn cứ cuối cùng.

### 4.3. Xác nhận thanh toán và phân bổ

Cần lưu mã bằng chứng xác nhận thực tế, bên liên quan, giá trị và đơn vị tiền, tham chiếu phần phân bổ, đối tượng đích, mốc xác nhận, người/vai trò xác minh và trạng thái đối soát. Khoản đã xác nhận nhưng chưa xác định phân bổ phải được theo dõi riêng; không tùy tiện gán cho lượt khám có chênh lệch gần bằng.

### 4.4. Khoản chờ xác định trách nhiệm

Một khoản chênh lệch cần có mã theo dõi, dòng nguồn, số tiền, lý do đang mở, vai trò phụ trách, bằng chứng cần làm rõ và trạng thái xử lý. Lý do nên phân biệt ít nhất:

- Chưa có phản hồi phù hợp cho dòng đang xét.
- Phản hồi đã kết luận phần của bên bảo hiểm nhưng phần còn lại chưa xác định bên chịu.
- Có bất nhất giữa phiên bản phí và phản hồi.
- Đã có mức chấp nhận nhưng bằng chứng thanh toán chưa đủ hoặc chưa khớp.

Hai loại cuối không được gộp với nhau: thiếu căn cứ phân bổ trách nhiệm khác với chưa nhận đủ tiền theo trách nhiệm đã xác nhận.

## 5. Luồng nghiệp vụ và ba trục trạng thái

```mermaid
flowchart TD
    A["Phạm vi phí có phiên bản"] --> B["Bản dự kiến có giả định"]
    A --> C["Bằng chứng phản hồi được tiếp nhận"]
    C --> D{"Đúng nguồn, mục đích và phạm vi?"}
    D -->|Chưa đạt| E["Giữ chờ xác minh, chưa dùng làm kết luận"]
    D -->|Đạt| F{"Kết luận cuối cùng cho phạm vi?"}
    F -->|Chưa| G["Giữ đúng loại phản hồi, phần chưa kết luận còn mở"]
    F -->|Có| H["Ghi nhận mức chấp nhận theo phạm vi"]
    H --> I["So sánh dự kiến và phân bổ trách nhiệm"]
    I --> J["Giữ riêng khoản chưa xác định bên chịu"]
    H --> K["Đối chiếu bằng chứng thanh toán đã xác nhận"]
    K --> L["Đã nhận được phân bổ và còn chờ nhận"]
```

Luồng này biểu diễn xử lý bằng chứng hành chính. Nó không yêu cầu thực hiện giao dịch hay gửi dữ liệu tới bên thứ ba.

Trên một lượt khám, nên theo dõi ít nhất ba trục độc lập:

| Trục | Trạng thái minh họa trong mô hình | Không được suy ra |
|---|---|---|
| Dự kiến | Chưa tính; còn phù hợp; không còn phù hợp | “Còn phù hợp” không có nghĩa được chấp nhận |
| Phản hồi | Chưa có; chờ xác minh; tạm thời; cuối cùng theo phạm vi; đã bị thay thế | “Cuối cùng” không có nghĩa đã nhận tiền |
| Thanh toán/đối soát | Chưa có bằng chứng; có phần chưa phân bổ; khớp một phần; khớp đủ; có chênh lệch | “Khớp đủ” một phạm vi không có nghĩa cả lượt đã hoàn tất |

Không nên thiết kế một trạng thái duy nhất “xong bảo hiểm”. Trạng thái tổng như vậy che khuất việc một số dòng đã có kết luận, một số dòng còn mở và số được chấp nhận có thể chưa được thanh toán đủ.

## 6. Sản phẩm mẫu: ca giả lập xuyên suốt từ dự kiến đến đối soát

### 6.1. Phạm vi và giả định

Ca chính chỉ có một bên chi trả bảo hiểm giả lập. Tất cả số tiền tính bằng VND, là số nguyên; không có thuế, lãi, nhiều bên bảo hiểm hoặc quy tắc làm tròn bổ sung. Không dùng số liệu của ca này để suy ra tỷ lệ hay điều kiện bảo hiểm thực tế.

Tại mốc `T0`, `N5C8/v1` có tổng giá trị 1.200.000. Bản dự kiến `D2J6` được tính trên đúng ba dòng:

| Dòng | Mô tả giả lập | Giá trị dòng | Bảo hiểm dự kiến | Người bệnh dự kiến |
|---|---|---:|---:|---:|
| `T6W2` | Dịch vụ A | 600.000 | 420.000 | 180.000 |
| `B9L4` | Dịch vụ B | 400.000 | 280.000 | 120.000 |
| `R3F7` | Dịch vụ C | 200.000 | 140.000 | 60.000 |
| **Tổng** | | **1.200.000** | **840.000** | **360.000** |

Các số dự kiến là dữ kiện của bộ mô phỏng, không phải một mức cam kết. Màn hình tại `T0` phải hiển thị “Dự kiến bảo hiểm: 840.000; chưa có mức chấp nhận cuối cùng”. Không hiển thị “Bảo hiểm đã duyệt: 840.000”.

### 6.2. Kết luận của bên chi trả và phần trách nhiệm còn mở

Tại `T1`, phản hồi giả lập `V8S4` được kiểm tra là có thẩm quyền và có kết luận cuối cùng cho phần của bên bảo hiểm trên toàn bộ `N5C8/v1`. Số chấp nhận của bảo hiểm theo dòng lần lượt là 420.000, 240.000 và 0. Tổng được chấp nhận là 660.000.

Bản đối chiếu hành chính nội bộ `M6A9` dựa trên phản hồi đó cùng bằng chứng phân bổ giả lập đã được vai trò có thẩm quyền xác nhận trong ca học tập. Bản này tách phần người bệnh đã xác định, phần cơ sở đã xác định chịu và khoản chưa xác định bên chịu:

| Dòng | Giá trị dòng | Bảo hiểm đã chấp nhận | Người bệnh đã xác định chịu | Cơ sở đã xác định chịu | Chưa xác định bên chịu |
|---|---:|---:|---:|---:|---:|
| `T6W2` | 600.000 | 420.000 | 180.000 | 0 | 0 |
| `B9L4` | 400.000 | 240.000 | 120.000 | 40.000 | 0 |
| `R3F7` | 200.000 | 0 | 120.000 | 0 | 80.000 |
| **Tổng** | **1.200.000** | **660.000** | **420.000** | **40.000** | **80.000** |

Khoản 80.000 ở `R3F7` là **chờ xác định trách nhiệm**, không phải phần bảo hiểm còn đang xét trong ca này. Phản hồi đã kết luận bảo hiểm chịu 0 ở dòng đó. Điều vẫn chưa được giải quyết là ai chịu 80.000 còn lại. Cơ sở phải giữ trạng thái chờ làm rõ; không tự cộng 80.000 vào người bệnh hoặc vào phần cơ sở chịu.

Tương tự, 420.000 của người bệnh và 40.000 của cơ sở là các giá trị đã có bằng chứng phân bổ riêng trong dữ kiện. Chúng không được tính bằng cách lấy tổng trừ số bảo hiểm một cách máy móc.

### 6.3. Đối chiếu với dự kiến

Quy ước chênh lệch bằng số sau khi xác nhận trừ số dự kiến, chỉ so sánh khi cùng phạm vi `N5C8/v1`:

| Thành phần | Dự kiến | Sau đối chiếu tại `T1` | Chênh lệch |
|---|---:|---:|---:|
| Bảo hiểm | 840.000 | 660.000 | -180.000 |
| Người bệnh | 360.000 | 420.000 | +60.000 |
| Cơ sở chịu | 0 theo giả định mô phỏng | 40.000 | +40.000 |
| Chưa xác định bên chịu | 0 theo giả định mô phỏng | 80.000 | +80.000 |

Tổng chênh lệch: `-180.000 + 60.000 + 40.000 + 80.000 = 0`.

Bảo hiểm giảm 180.000 so với dự kiến không đồng nghĩa người bệnh phải tăng 180.000. Trong dữ kiện này, người bệnh tăng 60.000, cơ sở chịu 40.000 và còn 80.000 cần làm rõ. Các số 0 của mô phỏng chỉ phản ánh cách bản dự kiến đã phân bổ hết giá trị tại `T0`, không chứng minh rằng lúc đó đã có quyết định cuối cùng về các bên.

### 6.4. Bằng chứng thanh toán xuất hiện sau quyết định

Tại `T2`, dữ liệu giả lập có bằng chứng `Z4E8` xác nhận 500.000 đã nhận và đã phân bổ đúng cho phần bảo hiểm của `N5C8/v1`. Không có bằng chứng xác nhận cho phần còn lại.

```text
Bảo hiểm đã chấp nhận:             660.000
Đã nhận, đã xác nhận và phân bổ:   500.000
Còn chờ nhận theo số chấp nhận:    160.000
Chưa xác định bên chịu:            80.000
```

Hai khoản cuối phục vụ hai hàng đợi khác nhau:

- **160.000:** phần bảo hiểm đã chấp nhận nhưng chưa có xác nhận nhận đủ trong phạm vi đang xét.
- **80.000:** phần giá trị chưa xác định bên chịu, không được tự gọi là công nợ bảo hiểm hoặc công nợ người bệnh.

Không cộng 160.000 và 80.000 rồi ghi “bảo hiểm còn nợ 240.000”. Không lấy 500.000 thực nhận thay cho 660.000 đã chấp nhận. Cũng không coi 500.000 là toàn bộ tiền đã thu của lượt khám, vì ca chưa cung cấp bằng chứng thu của người bệnh.

### 6.5. Quyết định thiết kế và tiêu chí chấp nhận của ca

Các quyết định thiết kế cần chốt ở mức nghiệp vụ:

1. Dự kiến `D2J6`, phản hồi `V8S4`, phân bổ trách nhiệm `M6A9` và xác nhận thanh toán `Z4E8` là các bằng chứng riêng, không ghi đè lẫn nhau. Cách này giữ được lý do con số thay đổi giữa `T0`, `T1` và `T2`.
2. Mỗi tổng trên màn hình truy nguyên được đến dòng và phiên bản phí. Việc này ngăn cùng tổng tiền nhưng khác phạm vi bị coi là khớp.
3. Người bệnh đã xác định chịu, cơ sở đã xác định chịu, bên bảo hiểm chấp nhận và khoản chờ trách nhiệm phải có nhãn riêng. Vì vậy 80.000 chưa rõ bên chịu không bị che trong phần người bệnh.
4. Số được bảo hiểm chấp nhận và số thực nhận của bảo hiểm có hai cột riêng. Nhờ đó quyết định cuối cùng không làm đóng việc còn chờ nhận 160.000.
5. Nhận lại cùng một bằng chứng không làm cộng thêm tiền hoặc tạo thêm trách nhiệm. Quy tắc này ngăn sự kiện nhận lặp biến thành hai khoản khác nhau.

Ca đạt yêu cầu khi người kiểm thử đọc được 840.000 là dự kiến, 660.000 là chấp nhận, 500.000 là đã nhận được phân bổ, 160.000 là còn chờ nhận theo số chấp nhận và 80.000 là chưa xác định bên chịu; không con số nào bị đổi nghĩa do chuyển màn hình.

### 6.6. Bộ tiêu chí nghiệm thu đầu-cuối

Bộ tiêu chí dưới đây cùng các bảng ở trên là sản phẩm đặc tả của ca. Mỗi hàng được kiểm trên bản chụp riêng; hàng ngoại lệ không làm thay đổi dữ kiện gốc.

| Mã | Given — dữ kiện đã có | When — sự kiện kiểm chứng | Then — đầu ra phải quan sát được |
|---|---|---|---|
| AC1 | `N5C8/v1`, chỉ có `D2J6` tại `T0` | Mở tóm tắt dự kiến | Hiện 840.000 dự kiến; ô chấp nhận là “chưa có”, không điền 840.000 hoặc 0 |
| AC2 | `V8S4` đúng nguồn, mục đích và toàn phạm vi tại `T1`; có `M6A9` | Xem phân bổ từng dòng | Tổng bảo hiểm 660.000; người bệnh 420.000; cơ sở 40.000; chờ trách nhiệm 80.000, với liên kết về nguồn |
| AC3 | Có thêm `Z4E8` tại `T2` | Đối chiếu phần bảo hiểm | Hiện đã nhận được phân bổ 500.000 và còn chờ nhận 160.000; không đổi 80.000 thành khoản bảo hiểm còn chờ nhận |
| AC4 | Đã ghi nhận `V8S4` và `Z4E8` | Nhận lại đúng mã, cùng nội dung hai bằng chứng | Các tổng và phân bổ giữ nguyên; chỉ thêm vết tiếp nhận nếu mô hình cần |
| AC5 | Nhánh độc lập: phản hồi chỉ có kết luận cho `T6W2` | Mở tóm tắt cả lượt | Chỉ ghi cuối cùng cho dòng đó; hai dòng khác là chưa có kết luận, không suy ra tổng 660.000 của ca đầy đủ |
| AC6 | Nhánh độc lập: phí đã có `N5C8/v2`, phản hồi vẫn tham chiếu `v1` | Kiểm tra khả năng sử dụng cho bản mới | Lưu phản hồi ở `v1`, mở việc xác minh phạm vi; không sao số cũ thành mức chấp nhận cho `v2` |

Ngoại lệ AC5 cần phân biệt “cuối cùng cho một dòng” với “cuối cùng cho toàn lượt”. Ngoại lệ AC6 giữ nguyên bằng chứng cũ nhưng không coi việc lưu lịch sử là cho phép sử dụng lại ở phiên bản mới.

## 7. Biến động thường gặp và cách giữ đúng ý nghĩa bằng chứng

Các nhánh dưới đây là tình huống kiểm chứng độc lập, không cộng dồn số tiền vào ca chính.

### 7.1. Đặt trùng lịch nhưng chỉ có một lượt hợp lệ

Hai lịch hẹn `G3X6` và `L8Q4` cùng tham chiếu hồ sơ giả lập `W5T9`. Một lịch đã bị xác nhận trùng và đóng theo quy trình có kiểm soát. BA cần kiểm tra rằng việc có hai lịch không tự tạo hai nghĩa vụ phí, hai bản chấp nhận hoặc hai khoản dự kiến cộng dồn.

Nếu mỗi lịch từng có một bản dự kiến, bản không còn phù hợp vẫn có thể được giữ để truy nguyên nhưng không tham gia tổng đang dùng. Việc chọn lịch hợp lệ không dựa vào số dự kiến có lợi hơn.

### 7.2. Gộp hồ sơ trùng sau phê duyệt

Hai hồ sơ giả lập `F2N8` và `C7J5` được đề nghị gộp. Chỉ sau khi người có thẩm quyền phê duyệt và có lưu vết, quan hệ định danh mới được cập nhật theo mô hình. Lịch sử phản hồi, lượt khám, dòng phí và khoản đối soát phải giữ tham chiếu nguồn và quan hệ truy nguyên.

Gộp định danh không phải gộp cộng số tiền. Cùng một phản hồi xuất hiện qua hai đường tham chiếu vẫn là một bằng chứng. Một phản hồi gắn sai chủ thể cần đi vào luồng xác minh, không được hợp thức hóa bằng thao tác gộp hồ sơ.

### 7.3. Hủy một dịch vụ đã có khoản thu giả lập

Một nhánh riêng có dòng dịch vụ `A9V2`, giá trị 200.000, dự kiến bảo hiểm 80.000 và người bệnh 120.000. Dữ kiện xác nhận người bệnh đã nộp 120.000; chưa có phản hồi cuối cùng hoặc thanh toán từ bảo hiểm. Sau đó có bằng chứng hủy hợp lệ, đảo toàn bộ giá trị dòng 200.000 và xác nhận nghĩa vụ hoàn cho người bệnh là 120.000 trong mô hình.

Cần phân biệt bốn việc:

- Dòng dịch vụ đã hủy và lịch sử giá trị bị đảo vẫn truy nguyên được.
- Bản dự kiến 80.000 không còn được dùng cho dòng đang hoạt động.
- Nghĩa vụ hoàn 120.000 đã được xác nhận là một trạng thái hành chính.
- “Đã hoàn” vẫn chưa được xác nhận nếu chưa có bằng chứng hoàn thực tế.

Không tạo một khoản “hoàn bảo hiểm 80.000” vì số dự kiến đó chưa từng là khoản bảo hiểm đã thanh toán. Nếu có phản hồi cuối cùng cũ cho dòng bị hủy trong một tình huống khác, phải giữ quan hệ phiên bản và đưa vào luồng làm rõ tác động; không xóa phản hồi cũ hoặc tự tái sử dụng nó cho dòng thay thế. Bài không hướng dẫn thực hiện giao dịch hoàn tiền.

### 7.4. Điều chỉnh kết quả có lưu vết

Kết quả giả lập `U6B3/v1` được điều chỉnh bằng `U6B3/v2` sau phê duyệt; bản cũ không bị xóa và quan hệ thay thế được lưu. Chỉ xét trạng thái phát hành, phiên bản và tham chiếu dịch vụ, không đưa dữ liệu hay đánh giá lâm sàng vào ca học tập.

Sự kiện điều chỉnh kết quả không tự thay đổi giá, mức dự kiến hoặc mức bảo hiểm đã chấp nhận. Nếu người có thẩm quyền xác định cần thay đổi phạm vi phí, phải có bằng chứng hành chính và phiên bản phí mới. Phản hồi cũ tiếp tục thuộc phiên bản mà nó đã xét cho đến khi có căn cứ thay thế phù hợp.

### 7.5. Phản hồi đến muộn, trùng hoặc sai phạm vi

| Sự kiện giả lập | Xử lý ý nghĩa nghiệp vụ | Hành vi phải ngăn |
|---|---|---|
| Nhận lặp đúng mã và cùng nội dung phản hồi | Ghi nhận sự kiện nhận lặp nếu cần, không cộng lại | Nhân đôi 660.000 thành 1.320.000 |
| Cùng mã nhưng nội dung khác | Giữ bất nhất để xác minh nguồn và phiên bản | Lặng lẽ ghi đè bằng bản đến sau |
| Phản hồi cho `v1` đến sau khi phí đã thành `v2` | Đính về phạm vi `v1`, đánh giá phần còn áp dụng theo quy tắc đã được xác nhận | Gắn toàn bộ số cũ cho `v2` |
| Phản hồi chỉ bao phủ một dòng | Kết luận cho đúng dòng; phần khác vẫn chờ | Đánh dấu cả lượt đã được chấp nhận cuối cùng |
| Thông báo thanh toán chưa có xác nhận thực tế | Lưu đúng loại bằng chứng; giữ số thực nhận chưa xác nhận | Chuyển thành “đã thu” |
| Tổng tiền đúng nhưng thiếu phân bổ | Giữ khoản chưa khớp và vai trò phụ trách | Tùy ý gán vào dòng còn thiếu |

Thứ tự tiếp nhận không đủ để xác định phản hồi có hiệu lực. Cần xét nguồn, mục đích, phiên bản, phạm vi và quan hệ thay thế. Một bản tạm thời đến muộn không thay thế bản cuối cùng đúng phạm vi.

## 8. Đối soát trách nhiệm và đối soát thanh toán là hai phép kiểm khác nhau

### 8.1. Kiểm tra phân bổ giá trị

Trong ca chỉ có một bên bảo hiểm và không có thành phần khác, hợp đồng kiểm tra là:

```text
Giá trị phí hợp lệ của phạm vi
= Bảo hiểm đã chấp nhận
+ Người bệnh đã xác định chịu
+ Cơ sở đã xác định chịu
+ Phần chưa xác định bên chịu
```

Với ca chính: `1.200.000 = 660.000 + 420.000 + 40.000 + 80.000`.

Phép kiểm này xác nhận các giá trị được giải thích đầy đủ về mặt mô hình. Nó không chứng minh đã thu đủ tiền hoặc các bên đã thực hiện thanh toán. Chỉ dùng số liệu có cùng đơn vị tiền, cùng bản chụp và không bị cộng trùng. Một phạm vi thiếu dữ kiện không được ép cân bằng bằng cách gán chênh lệch cho người bệnh.

### 8.2. Kiểm tra số chấp nhận và số thực nhận

Đối với phần bảo hiểm của ca chính:

```text
Còn chờ nhận theo số chấp nhận
= Số đã chấp nhận đang áp dụng
- Số đã nhận được xác nhận và phân bổ hợp lệ
```

Kết quả là `660.000 - 500.000 = 160.000`. Công thức này áp dụng vì ca không có đảo khoản thanh toán, khoản nhận vượt hoặc điều chỉnh khác. Nếu có các sự kiện đó, cần thể hiện riêng phần điều chỉnh và quan hệ nguồn; không tự cắt kết quả âm về 0 để che sai lệch.

Một khoản đã nhận nhưng chưa phân bổ không nằm trong số thực nhận của riêng phạm vi này. Một khoản được phân bổ cho phạm vi khác cũng không thể được tính chỉ vì cùng người bệnh.

### 8.3. Kiểm tra điều kiện đóng việc

Có thể đóng một việc làm rõ phản hồi khi đủ bằng chứng kết luận cho phạm vi của việc đó. Có thể đóng một việc đối soát khi phần chấp nhận đã khớp với bằng chứng thanh toán phù hợp và không còn chênh lệch thuộc phạm vi ấy. Hai quyết định đóng việc không được dùng thay cho nhau.

Lượt khám còn khoản chờ trách nhiệm 80.000 phải tiếp tục hiển thị việc cần xử lý. Việc bảo hiểm đã có kết luận cuối cùng không phải lý do để ẩn khoản đó hoặc coi toàn bộ viện phí đã hoàn tất.

## 9. Phân quyền và cách trình bày cho người dùng

Quyền đọc dự kiến, kiểm tra phản hồi, xác nhận phân bổ và kiểm tra thanh toán nên được tách theo nhiệm vụ. Bảng sau là gợi ý cho mô hình học tập, không khẳng định cơ cấu chức danh của mọi cơ sở.

| Vai trò nghiệp vụ | Thông tin tối thiểu cần xem | Giới hạn cần kiểm chứng |
|---|---|---|
| Tiếp nhận | Định danh hành chính tối thiểu, lịch/lượt liên quan, dự kiến có nhãn, trạng thái phản hồi | Không sửa phản hồi của bên chi trả hoặc tự xác nhận đã thu |
| Xử lý quyền lợi | Dòng phí thuộc phạm vi, nguồn phản hồi, kết luận và lịch sử phiên bản | Không nâng dự kiến thành chấp nhận bằng thao tác thủ công không có căn cứ |
| Đối soát | Số đã chấp nhận, bằng chứng thanh toán, phân bổ và chênh lệch | Không thay đổi nội dung phản hồi gốc hoặc lấy khoản chưa khớp để đóng chênh lệch |
| Người có thẩm quyền xử lý ngoại lệ | Hồ sơ chênh lệch và bằng chứng cần thiết cho quyết định | Ghi lý do, phạm vi, người phê duyệt và giá trị trước/sau |
| Người bệnh qua kênh được phép | Phần tóm tắt được phép công bố về lượt của mình, nhãn dự kiến/chấp nhận/chờ làm rõ | Không lộ ghi chú nội bộ, thông tin của người khác hoặc phản hồi thô vượt phạm vi cho phép |

Dữ liệu phục vụ đối soát không mặc nhiên cần nội dung kết quả chuyên môn. Trong ca học tập, chỉ dùng mã mờ và trạng thái phiên bản. Việc truy cập, xác nhận hoặc thay thế bằng chứng cần lưu vết vai trò, hành động, đối tượng, thời điểm và lý do theo phạm vi được phép.

Nhãn màn hình nên đặt con số cạnh ý nghĩa của nó:

- “Dự kiến bảo hiểm: 840.000 VND, theo bản `D2J6`, chưa phải mức chấp nhận.”
- “Bảo hiểm đã chấp nhận: 660.000 VND, phản hồi `V8S4`, phạm vi `N5C8/v1`.”
- “Bảo hiểm đã nhận và đối soát: 500.000 VND; còn chờ nhận theo số chấp nhận: 160.000 VND.”
- “Người bệnh đã xác định chịu: 420.000 VND; cơ sở đã xác định chịu: 40.000 VND; còn 80.000 VND chưa xác định bên chịu.”

Nếu chưa có phản hồi cuối cùng, hiển thị “chưa có” kèm trạng thái chờ. Nếu chỉ một phần phạm vi đã có kết luận, phải thể hiện phần đó và phần còn mở thay vì một nhãn xanh cho cả lượt.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong vận hành | Cách sửa ở mức nghiệp vụ |
|---|---|---|
| Gọi mọi số liên quan bảo hiểm là “đã duyệt” | Nhân viên hiểu dự kiến thành cam kết | Phân loại bằng chứng, đặt nhãn và nguồn ngay cạnh số |
| Dùng trạng thái “complete” để kết luận đã chấp nhận | Nhầm hoàn tất xử lý kỹ thuật với kết luận tiền | Đặc tả riêng mục đích, mức độ kết luận và giá trị theo phạm vi |
| Lấy tổng phí trừ bảo hiểm để tính phần người bệnh | Ép người bệnh gánh khoản chưa xác định trách nhiệm | Có cột cơ sở chịu và khoản chờ; yêu cầu căn cứ phân bổ |
| Lấy số được chấp nhận làm số đã thu | Đóng đối soát khi chưa có bằng chứng tiền | Duy trì trục thanh toán và nguồn xác nhận riêng |
| Chỉ so tổng tiền, không so dòng và phiên bản | Áp phản hồi cho nhầm dịch vụ hoặc bản phí | Đối chiếu phạm vi trước, so số tiền sau |
| Gộp hồ sơ người bệnh rồi cộng tất cả bản dự kiến | Tăng sai tổng dự tính và số cần theo dõi | Giữ lịch sử định danh, nhận diện cùng một bằng chứng và loại phần hết phù hợp khỏi tổng hiện hành |
| Hủy dịch vụ rồi xóa lịch sử hoặc coi nghĩa vụ hoàn là đã hoàn | Mất dấu giá trị trước hủy và trạng thái thanh toán thật | Lưu bằng chứng đảo/hủy, nghĩa vụ hoàn và xác nhận thực tế riêng |
| Sửa kết quả rồi tự tính lại quyền lợi | Phát sinh thay đổi tài chính không có phê duyệt | Tách phiên bản kết quả khỏi quyết định thay đổi phạm vi phí |

## Bài thực hành

Bốn bài độc lập, không cộng số liệu giữa các bài hoặc với sản phẩm mẫu. Tất cả số tiền đều là VND giả lập; chỉ phân tích dữ liệu hành chính, không thực hiện hồ sơ hoặc giao dịch thật.

### Bài 1. Đặt nhãn khi chưa có kết luận

**Đầu vào:** Bản phí `L2D8/v1` có giá trị 600.000. Mô phỏng `U3H7` dự kiến bảo hiểm 420.000, người bệnh 180.000. Có thông điệp `A4K6` ghi “tiếp nhận thành công” nhưng không chứa kết luận tiền; chưa có bằng chứng thanh toán. Trong một phép thử **tách biệt**, phản hồi `A4K7` được xác nhận đúng thẩm quyền, đúng phạm vi và có kết luận cuối cùng bảo hiểm chấp nhận 0; chưa có căn cứ về phần người bệnh hoặc cơ sở chịu.

**Đầu ra:** Viết ba nhãn màn hình cho ca chỉ có `A4K6`: dự kiến, chấp nhận, thực nhận. Viết thêm hai nhãn cho phép thử `A4K7`: mức bảo hiểm chấp nhận và trách nhiệm phần còn lại. Giải thích khác biệt giữa chưa biết và số 0 đã được xác nhận; không tự tính phần người bệnh.

### Bài 2. Kết luận một phần và khoản chưa phân bổ

**Đầu vào:** `H2P9/v1` gồm dòng `D1` trị giá 500.000 và `D2` trị giá 300.000; dự kiến bảo hiểm lần lượt 350.000 và 210.000. Phản hồi `R6K2` đúng nguồn, cuối cùng **chỉ cho D1**, chấp nhận 350.000. Chưa có phản hồi cho D2. Bằng chứng `S3B8` xác nhận đã nhận 200.000 và phân bổ đúng phần bảo hiểm D1. Một khoản khác `S3B9` xác nhận đã nhận 50.000 nhưng chưa xác định phạm vi phân bổ. Không có dữ liệu xác định phần người bệnh hoặc cơ sở chịu ở cả hai dòng.

**Đầu ra:** Lập bảng hai dòng với các cột dự kiến bảo hiểm, chấp nhận, đã nhận được phân bổ, còn chờ nhận theo số chấp nhận và giới hạn kết luận. Đặt khoản 50.000 ở đúng nơi theo dõi. Viết một câu giải thích vì sao không được công bố tổng chấp nhận cuối cùng hoặc tổng còn chờ nhận cho toàn bộ `H2P9/v1`.

### Bài 3. Hủy sau thu và giữ lịch sử

**Đầu vào:** Phạm vi `K3D7/v1` chỉ có dòng `C8`, giá trị 250.000; mô phỏng `E6B2` dự kiến bảo hiểm 100.000, người bệnh 150.000. Bằng chứng thu `T8C5` xác nhận người bệnh đã nộp 150.000. Chưa có phản hồi cuối cùng hoặc bằng chứng nhận tiền từ bảo hiểm. Bằng chứng hủy `X2M4` được phê duyệt, tạo `K3D7/v2` đảo toàn bộ dòng 250.000 và xác nhận nghĩa vụ hoàn người bệnh 150.000; chưa có bằng chứng hoàn thực tế. Sau đó có thông điệp tạm thời `R2H9` cho `v1`, mang số dự tính bảo hiểm 100.000, không phải kết luận cuối cùng.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then cho: tổng đang hoạt động sau hủy, nghĩa vụ hoàn so với đã hoàn, phản hồi đến muộn và truy nguyên bằng chứng. Nêu một hành vi vượt quyền cần ngăn khi vai trò tiếp nhận xem các nhãn này. Không mô tả cách thực hiện hoàn tiền.

### Bài 4. Tổng hợp đối chiếu ba lớp bằng chứng

Dùng một ca độc lập khác, không cộng số liệu vào ca chính:

- Phạm vi phí giả lập `P4Y7/v1` có tổng 900.000 VND.
- Bản dự kiến `E8K3` ghi bảo hiểm 630.000 và người bệnh 270.000.
- Phản hồi có thẩm quyền `J5R2` đã kết luận cuối cùng phần của bảo hiểm trên toàn phạm vi, chấp nhận 500.000.
- Dữ liệu phân bổ được xác nhận riêng: người bệnh 300.000, cơ sở chịu 20.000, chưa xác định bên chịu 80.000.
- Bằng chứng `S9D6` xác nhận đã nhận và phân bổ 350.000 cho phần bảo hiểm của đúng phạm vi này. Không có dữ kiện xác nhận khoản thu từ người bệnh.

Yêu cầu:

1. Viết bốn dòng tóm tắt cho màn hình để phân biệt dự kiến, chấp nhận, thực nhận và phần còn chờ.
2. Kiểm tra tổng phân bổ; tính chênh lệch bảo hiểm so với dự kiến và khoản còn chờ nhận theo mức chấp nhận.
3. Giải thích vì sao không được gán toàn bộ phần bảo hiểm giảm cho người bệnh.
4. Nếu `J5R2` được nhận lặp, nêu điều gì phải giữ nguyên.
5. Nếu sau đó có `P4Y7/v2`, liệt kê bằng chứng cần làm rõ trước khi dùng `J5R2` cho bản mới.

Bài làm cần chỉ rõ nguồn và phạm vi của từng số, không suy diễn thêm điều kiện bảo hiểm, thời hạn xử lý, số người bệnh đã trả hoặc cách thực hiện giao dịch.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Các nhãn khi chỉ có `A4K6`:

- “Dự kiến bảo hiểm 420.000, theo `U3H7`, phạm vi `L2D8/v1`, chưa chốt.”
- “Chưa có mức chấp nhận cuối cùng; `A4K6` chỉ xác nhận tiếp nhận.”
- “Thực nhận: chưa có bằng chứng thanh toán được xác nhận.”

Ở phép thử `A4K7`, hiện “Bảo hiểm đã chấp nhận 0, theo `A4K7`, phạm vi `L2D8/v1`” và “600.000 chưa xác định bên chịu trong dữ kiện bài”. Không hiện người bệnh chịu 600.000: bảo hiểm đã kết luận 0 nhưng chưa có bằng chứng phân bổ phần còn lại. Thiếu bằng chứng là chưa biết, còn 0 của `A4K7` là kết luận có căn cứ; 0 đó không chứng minh tình trạng tiền đã nhận.

**Bài 2.** Bảng kết quả đúng phạm vi:

| Dòng | Dự kiến bảo hiểm | Chấp nhận | Đã nhận được phân bổ | Còn chờ nhận theo số chấp nhận | Giới hạn kết luận |
|---|---:|---|---|---|---|
| D1 | 350.000 | 350.000 theo `R6K2` | 200.000 theo `S3B8` | 150.000 | Cuối cùng cho phần bảo hiểm D1; chưa xác định trách nhiệm 150.000 giá trị dòng còn lại |
| D2 | 210.000 | Chưa có kết luận | Chưa có phân bổ được xác nhận | Chưa đủ căn cứ tính | Không thay số thiếu bằng 0 hoặc bằng dự kiến; chưa đủ căn cứ phân chia trách nhiệm dòng này |

Khoản 50.000 của `S3B9` ở hàng đợi đã nhận nhưng chưa khớp phân bổ, không cộng vào D1 hoặc D2 và không dùng để giảm 150.000 còn chờ nhận của D1. Con số 150.000 chờ nhận D1 là `350.000 - 200.000`; nó khác 150.000 giá trị dòng D1 chưa phân bổ trách nhiệm là `500.000 - 350.000`. Hai khoản tình cờ bằng nhau vẫn là hai ý nghĩa khác nhau. Toàn phạm vi mới có kết luận một phần, nên chỉ báo tổng đã chấp nhận **trên phần đã kết luận** 350.000 và phần D2 còn mở, không công bố đó là tổng cuối cùng toàn phạm vi.

**Bài 3.** Bộ tiêu chí mẫu:

1. **Given** `X2M4` được phê duyệt và đảo toàn bộ dòng ở `v2`, **When** xem tổng đang hoạt động, **Then** giá trị dòng đang hoạt động là 0; dự kiến `E6B2` của `v1` không tham gia tổng hiện hành nhưng vẫn có trong lịch sử.
2. **Given** `T8C5` xác nhận đã thu 150.000 và `X2M4` xác nhận nghĩa vụ hoàn 150.000, **When** xem trạng thái hoàn, **Then** hiện “Nghĩa vụ hoàn 150.000; chưa có bằng chứng đã hoàn”, không gắn nhãn “đã hoàn”. Nghĩa vụ là quyết định hành chính, không phải bằng chứng giao dịch.
3. **Given** `R2H9` là thông điệp tạm thời thuộc `v1`, **When** nhận sau hủy, **Then** giữ đúng loại và tham chiếu `v1`, không khôi phục dự kiến vào tổng `v2`, không tạo chấp nhận hoặc hoàn bảo hiểm 100.000. Ca chưa có bằng chứng bảo hiểm đã trả khoản đó.
4. **Given** người kiểm tra có quyền truy nguyên, **When** đọc thay đổi, **Then** tìm được `v1`, `v2`, `E6B2`, `T8C5`, `X2M4`, `R2H9`, vai trò phê duyệt, lý do và quan hệ trước/sau; không xóa bản cũ. Nếu dữ liệu vết phê duyệt thiếu, phải báo thiếu để xác minh thay vì tự bổ sung.

Vai trò tiếp nhận không được tự xác nhận đã hoàn hoặc sửa nội dung phản hồi bảo hiểm. Quyền nhìn thấy trạng thái không đồng nghĩa quyền xác nhận một bằng chứng mới.

**Bài 4.** Trả lời năm yêu cầu tương ứng:

1. Bốn dòng màn hình: (i) “Dự kiến bảo hiểm 630.000, người bệnh 270.000, `E8K3`, `P4Y7/v1`”; (ii) “Bảo hiểm chấp nhận 500.000 theo `J5R2`, toàn `P4Y7/v1`”; (iii) “Đã nhận được phân bổ bảo hiểm 350.000 theo `S9D6`; còn chờ nhận theo số chấp nhận 150.000”; (iv) “Người bệnh đã xác định chịu 300.000; cơ sở 20.000; chờ trách nhiệm 80.000; chưa có dữ kiện thu người bệnh”.
2. Tổng phân bổ `500.000 + 300.000 + 20.000 + 80.000 = 900.000`, khớp phạm vi phí. Chênh lệch bảo hiểm `500.000 - 630.000 = -130.000`; còn chờ nhận `500.000 - 350.000 = 150.000`. Phân bổ cân bằng không chứng minh thanh toán đã đủ.
3. Người bệnh tăng `300.000 - 270.000 = 30.000`, cơ sở chịu thêm 20.000, còn 80.000 chưa rõ bên chịu; `-130.000 + 30.000 + 20.000 + 80.000 = 0`. Vì có căn cứ phân bổ riêng, không chuyển cả 130.000 giảm của bảo hiểm cho người bệnh.
4. Khi nhận lại đúng `J5R2` cùng nội dung, giữ số chấp nhận 500.000, các phân bổ và các khoản chờ không đổi. Nếu cùng mã khác nội dung thì phải giữ bất nhất để xác minh, không coi là nhận lặp an toàn.
5. Với `P4Y7/v2`, cần biết dòng/giá trị nào đổi, quan hệ `v1`–`v2`, nguồn và phạm vi hiệu lực của `J5R2`, cùng bằng chứng có thẩm quyền về việc giữ hoặc thay kết luận và tác động tới phân bổ. Chưa có đủ căn cứ thì vẫn gắn `J5R2` với `v1`, không tự áp 500.000 sang `v2`; cũng không tự chuyển `S9D6` sang bản mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phản hồi có thẩm quyền vẫn phải được kiểm tra mục đích trước khi dùng làm mức chấp nhận cuối cùng?
2. “Chưa có kết luận bảo hiểm” khác “bảo hiểm chấp nhận 0” ở điểm nào? Nhãn nào có thể dùng số 0?
3. Một kết luận cuối cùng cho một dòng có cho phép đánh dấu cả lượt đã xong không? Vì sao?
4. Vì sao một khoản đã nhận nhưng chưa phân bổ không được dùng để đóng chênh lệch của lượt có số tiền gần bằng?
5. Gộp hồ sơ trùng sau phê duyệt làm thay đổi điều gì, và không tự làm thay đổi điều gì trong chuỗi bằng chứng tài chính?
6. Kết quả được điều chỉnh sang phiên bản mới có tự làm thay đổi mức chấp nhận bảo hiểm không? Cần giữ những dấu vết nào?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Nguồn có thẩm quyền chỉ giải quyết yếu tố nguồn; phản hồi có thể chỉ báo tình trạng quyền lợi, dự tính hoặc tiếp nhận. Chỉ dùng làm kết luận khi đã xác minh đúng mục đích, mức độ kết luận và phạm vi/phiên bản; tên trạng thái chung không đủ thay các kiểm tra này.
2. “Chưa có” là thiếu bằng chứng nên chưa biết số chấp nhận. “Chấp nhận 0” cần kết luận có căn cứ bằng không cho đúng phạm vi. Chỉ nhãn chấp nhận của phạm vi đã xác nhận bằng không mới dùng 0 theo dữ kiện này; không từ đó suy ra người bệnh phải chịu hết hoặc đã nhận 0 tiền.
3. Không. Kết luận đó chỉ đóng phần việc của dòng được xét; các dòng khác có thể thiếu phản hồi, và ngay dòng đã kết luận vẫn có thể chưa khớp thanh toán. Cần hiển thị trạng thái theo phạm vi thay vì một nhãn hoàn tất toàn lượt.
4. Số tiền tương tự không chứng minh quan hệ phân bổ. Phải có căn cứ liên kết đúng đối tượng, bên liên quan, dòng và phiên bản; nếu chưa có thì giữ khoản chưa khớp riêng để tránh đóng nhầm chênh lệch hoặc tính một khoản hai lần.
5. Gộp làm cập nhật quan hệ định danh theo phê duyệt, vẫn giữ tham chiếu nguồn và lịch sử. Nó không tạo thêm lượt/dòng phí, nhân đôi cùng phản hồi hoặc khoản nhận, không tự đổi mức chấp nhận hay hợp thức hóa bằng chứng gắn sai chủ thể.
6. Không. Phiên bản kết quả là đầu ra của dịch vụ, khác phiên bản phí và quyết định của bên chi trả. Giữ bản kết quả cũ/mới, quan hệ thay thế và phê duyệt; nếu có thay đổi phí được xác nhận thì cần bằng chứng hành chính, phiên bản phí và căn cứ áp dụng phản hồi tương ứng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi số dự kiến có nguồn mô phỏng, giả định và nhãn chưa chốt; không được đặt ở cột chấp nhận.
- [ ] Mỗi kết luận dùng để phân bổ có nguồn có thẩm quyền, đúng mục đích, dòng và phiên bản phí; có chỉ rõ phạm vi đã xét.
- [ ] Mỗi dòng chưa có kết luận hiển thị chưa biết/chờ; số 0 chỉ xuất hiện khi có căn cứ bằng không.
- [ ] Phản hồi một phần không làm trạng thái toàn lượt thành hoàn tất; phần chưa được xét vẫn nhìn thấy được.
- [ ] Phân bổ trách nhiệm tách bảo hiểm, người bệnh, cơ sở và chưa xác định; không ép cân bằng vào người bệnh.
- [ ] Số đã nhận theo phạm vi chỉ gồm bằng chứng đã xác nhận, đã phân bổ; khoản chưa khớp được theo dõi riêng.
- [ ] Kiểm thử hai phép tính riêng: cân bằng phân bổ và còn chờ nhận; không cộng khoản chờ trách nhiệm vào khoản bảo hiểm chờ nhận.
- [ ] Nhận lặp cùng bằng chứng không đổi tổng; cùng mã khác nội dung hoặc sai phiên bản phải tạo tình trạng cần xác minh.
- [ ] Lịch trùng và gộp hồ sơ đã phê duyệt không tạo thêm phí hoặc nhân đôi bằng chứng; tham chiếu nguồn còn truy nguyên được.
- [ ] Hủy sau thu giữ bằng chứng đảo/hủy, khoản đã thu và nghĩa vụ hoàn; chưa có bằng chứng hoàn thì không gắn “đã hoàn”.
- [ ] Điều chỉnh kết quả giữ bản cũ/mới và vết phê duyệt; không tự đổi phí hoặc mức chấp nhận từ sự kiện sửa kết quả.
- [ ] Kiểm thử giới hạn đọc/sửa theo vai trò; tài liệu chỉ dùng dữ liệu giả lập và mô hình thông tin, không có quyền lợi thật, thủ tục hồ sơ hoặc giao dịch, nội dung lâm sàng hay tư vấn pháp lý/tài chính.

## Tóm tắt

Phân tích quyền lợi bảo hiểm ở cơ sở y tế cần giữ được chuỗi bằng chứng: dữ liệu mô phỏng tạo mức dự kiến, phản hồi có thẩm quyền xác định phần được chấp nhận trong một phạm vi, còn bằng chứng thanh toán cho biết số thực tế đã xác nhận và phân bổ. Phiên bản, dòng dịch vụ và nguồn thông tin quan trọng không kém số tiền.

Khi một bên giảm mức dự kiến, trách nhiệm phần chênh lệch vẫn cần căn cứ riêng. Giữ khoản chờ xác định bên chịu, số còn chờ nhận và lịch sử thay đổi thành các khái niệm độc lập giúp tránh hứa sai, thu sai hoặc đóng việc quá sớm.

## Tài liệu tham khảo

- [HL7 FHIR R4: CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): tham khảo ranh giới thông tin phản hồi quyền lợi.
- [HL7 FHIR R4: ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): tham khảo kết quả xét xử lý và sự khác nhau về mục đích phản hồi.
- [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): tham khảo liên kết thông tin thanh toán với đối tượng cần đối soát.

Các nguồn trên phục vụ phân biệt mô hình thông tin; không quy định tỷ lệ, điều kiện hoặc trách nhiệm thanh toán cho các số liệu giả lập trong bài. Tên trường, mã trạng thái và quy trình nội bộ của bài không phải tuyên bố tuân thủ một hồ sơ triển khai FHIR.
