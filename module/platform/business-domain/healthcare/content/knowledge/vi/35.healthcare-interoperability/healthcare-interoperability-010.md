# Đối chiếu dữ liệu thiếu sau khi một bên tạm ngừng kết nối

> **Trọng tâm bài học:** Đối chiếu hai bản chụp hành chính đã chốt theo phạm vi, khóa, trường và tham chiếu để chỉ rõ bằng chứng của từng chênh lệch. **Nguyên tắc cốt lõi:** Bằng số dòng hoặc tổng điểm không chứng minh cùng tập đối tượng; kết luận phải có giới hạn và không làm thay đổi bản chụp gốc.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết hợp đồng đối chiếu nêu rõ hai bản chụp, tập đối tượng, khóa so sánh và các điều kiện loại trừ.
2. Phân loại toàn bộ hợp của hai tập mã thành các nhóm không chồng lấn.
3. Giải thích bằng số liệu vì sao bằng nhau về số dòng và tổng điểm vẫn có thể thiếu dữ liệu.
4. Phân biệt thiếu đối tượng, khác phiên bản, mâu thuẫn cùng phiên bản và thiếu liên kết tham chiếu.
5. Lập biên bản có bằng chứng cho từng chênh lệch, phân quyền xem xét và tiêu chí đóng phát hiện.

Kiến thức BA nền tảng đã được học ở BUSINESS_ANALYSIS. Bài này tập trung vào ý nghĩa nghiệp vụ của chênh lệch trong bối cảnh liên thông dữ liệu y tế.

## 1. Bối cảnh và giới hạn của bài học

Sau một khoảng gián đoạn liên thông, hai bên có thể cùng báo “đủ số dòng” nhưng vẫn đang giữ những tập đối tượng khác nhau. Bài toán nghiệp vụ là xác định chính xác đối tượng nào thiếu, đối tượng nào chỉ xuất hiện ở một bên, đối tượng nào cùng mã nhưng khác dấu phiên bản, và bằng chứng nào còn thiếu trước khi kết luận.

Bài này dùng **hai bản chụp giả lập đã chốt** sau khoảng trống đồ chơi có tên **GAP-MAY-TIM**. Khoảng trống là giả định được cho sẵn, không phải sự cố cần tạo ra hoặc tái hiện. Người học chỉ đối chiếu các bảng trong bài và lập biên bản hành chính. Không thao tác kết nối, không gửi lại dữ liệu, không sửa hệ thống và không mô phỏng quy trình tấn công.

> **Điểm cần nhớ:** “Không thấy trong bản chụp của bên nhận” chỉ là một phát hiện trong phạm vi đối chiếu đã thống nhất. Nó chưa chứng minh đối tượng chưa từng tồn tại, đã bị xóa, cần được tạo thêm hay được phép sử dụng.

Các giới hạn xuyên suốt:

- Chỉ dùng mã mờ, nhãn mờ và điểm học tập không quy đổi được sang tiền, quyền lợi hay nguồn lực.
- Không có hồ sơ người thật, dữ liệu lâm sàng, lịch hẹn thật, sự kiện chăm sóc hay giao dịch thanh toán.
- Không suy ra chẩn đoán, chỉ định chuyên môn hoặc quyết định điều trị từ bất kỳ chênh lệch nào.
- Không trình bày thủ tục gây gián đoạn, tái phát thông điệp, địa chỉ dịch vụ, thông tin đăng nhập hoặc cách triển khai truyền dữ liệu.
- Sản phẩm của bài là **danh sách chênh lệch và kết luận về bằng chứng**, không phải bộ lệnh khôi phục.

## 2. Giữ đúng ranh giới đối tượng nghiệp vụ

Trong phân tích vận hành cơ sở y tế, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định dịch vụ và kết quả là những đối tượng khác nhau. Một mã hồ sơ không thay thế mã lịch hẹn; có lịch hẹn không chứng minh đã có lượt khám; có chỉ định không chứng minh đã có kết quả.

Để giữ bài thực hành hoàn toàn phi lâm sàng, các loại dưới đây chỉ là **nhãn phân loại hành chính của mô hình đồ chơi**:

| Nhãn loại | Khái niệm dùng để phân biệt | Điều không được suy ra từ sự xuất hiện của nhãn |
|---|---|---|
| K1 | Nhãn tham chiếu cho khái niệm hồ sơ người bệnh | Không xác nhận danh tính hoặc có người bệnh thật |
| K2 | Nhãn tham chiếu cho khái niệm lịch hẹn | Không xác nhận một lịch hẹn thật đã được đặt |
| K3 | Nhãn tham chiếu cho khái niệm lượt khám | Không xác nhận một lần tiếp nhận hoặc chăm sóc |
| K4 | Nhãn tham chiếu cho khái niệm chỉ định dịch vụ | Không thể hiện yêu cầu thực hiện chuyên môn |
| K5 | Nhãn tham chiếu cho khái niệm kết quả | Không chứa kết quả lâm sàng hoặc kết luận chuyên môn |

Các liên kết trong bảng chỉ là cạnh tham chiếu giữa các mã đồ chơi. Chúng giúp người học phát hiện “dòng con có mặt nhưng mã được tham chiếu vắng mặt”, không tái dựng một hành trình khám chữa bệnh.

Một quan hệ tham chiếu hợp lệ về hình thức cũng chưa chứng minh chuỗi dữ liệu có cùng dấu phiên bản. Vì vậy cần tách ba câu hỏi:

- **Hiện diện:** mã cần có có nằm trong bản chụp không?
- **Nhất quán:** các trường được thống nhất để so sánh có khớp không?
- **Liên kết:** mã được tham chiếu có nằm trong tập được phép kiểm tra không?

## 3. Chốt hợp đồng đối chiếu trước khi tính chênh lệch

“Hợp đồng đối chiếu” trong bài là bảng quy ước được các vai trò giả lập thống nhất. Nó không phải hợp đồng cung cấp dịch vụ.

| Thành phần | Quy ước của tình huống |
|---|---|
| Khoảng trống đồ chơi | GAP-MAY-TIM, chỉ là nhãn bối cảnh được cho sẵn |
| Bản chụp kỳ vọng | SN-Q7, do bên A cung cấp |
| Bản chụp đối chiếu | SN-Z2, do bên B cung cấp |
| Tính bất biến | Hai bảng đã chốt và không được sửa trong lúc phân tích |
| Phạm vi | Toàn bộ các dòng được công bố trong hai bảng của bài |
| Khóa đối tượng | Cột “Mã”; mỗi mã chỉ có một dòng trong từng bản chụp |
| Khóa dùng chung | Trong mô hình này, hai bên đã thống nhất cùng một không gian mã |
| Trường so sánh | Loại, dấu phiên bản, nhãn nội dung, điểm và mã tham chiếu |
| Vai trò của SN-Q7 | Tập kỳ vọng cho phép so sánh này, không phải chân lý lâm sàng |
| Vai trò của điểm | Số kiểm tra học tập, không quy đổi và không dùng để xác lập quyền lợi |
| Kết quả được phép tạo | Biên bản chênh lệch, bảng bằng chứng và đề xuất xem xét |
| Kết quả không được phép tạo | Thay đổi dữ liệu, gộp hồ sơ, quyết định chuyên môn hoặc thanh toán |

### 3.1 Các điều kiện đầu vào phải được xác nhận

Trước khi lấy hiệu hai tập, người phân tích phải biết:

- Hai bảng có cùng phạm vi đã công bố hay không.
- Mỗi bảng có được tuyên bố là đầy đủ cho phạm vi đó hay chỉ là phần người xem được phép thấy.
- Hai bên có thật sự dùng cùng khóa hay cần bảng ánh xạ đã được phê duyệt.
- Một mã có xuất hiện lặp trong cùng bản chụp hay không.
- Các cột được so sánh có cùng ý nghĩa và quy ước.
- Những tham chiếu nào được yêu cầu hiện diện trong phạm vi, những tham chiếu nào được cho phép nằm ngoài.

Nếu một bên chỉ cung cấp phần dữ liệu được lọc theo quyền xem, không được gọi các mã vắng mặt là “thiếu ở hệ thống bên đó”. Kết luận đúng là **chưa đủ bằng chứng về phạm vi**.

Nếu hai bên không dùng chung không gian mã và chưa có ánh xạ được phê duyệt, phép lấy hiệu trực tiếp không hợp lệ. Không tự tạo ánh xạ bằng tên gần giống, số điểm bằng nhau hoặc loại đối tượng giống nhau.

### 3.2 Dấu phiên bản và nhãn nội dung đều là mã mờ

Dấu phiên bản chỉ biểu diễn danh tính phiên bản theo quy ước của bài. Không thể xếp mới cũ dựa trên chữ cái, chữ số hoặc vị trí trong bảng.

Nhãn nội dung là một nhãn giả lập dùng để kiểm tra bình đẳng, không phải nội dung hồ sơ và không phải chỉ dẫn tạo hay phân tích thông điệp. Hai nhãn khác nhau chỉ đủ để kết luận “khác nhãn nội dung trong hợp đồng đối chiếu”.

Nếu dấu phiên bản khác nhau, chưa được tự chọn một bên để ghi đè bên kia. Nếu dấu phiên bản giống nhau mà nhãn nội dung khác nhau, cần ghi riêng mâu thuẫn đó, không bỏ qua vì “phiên bản đã khớp”.

## 4. Bộ dữ liệu giả lập đã chốt

Mọi mã trong bảng là mã mờ. Ký hiệu ∅ nghĩa là không có tham chiếu trong mô hình. Tất cả tham chiếu khác ∅ đều được hợp đồng yêu cầu nằm trong cùng bản chụp; không có ngoại lệ ngoài phạm vi trong tình huống chính.

### 4.1 Bản chụp kỳ vọng SN-Q7 của bên A

| Mã | Loại | Dấu phiên bản | Nhãn nội dung | Điểm | Tham chiếu |
|---|---|---|---|---:|---|
| J7Q | K1 | v-A6 | m-T7 | 4 | ∅ |
| R2M | K2 | v-B4 | m-P4 | 7 | J7Q |
| V8T | K3 | v-C8 | m-Q8 | 3 | R2M |
| K4P | K4 | v-D3 | m-L2 | 6 | V8T |
| C9L | K4 | v-E5 | m-H6 | 5 | V8T |
| N6X | K5 | v-F2 | m-W3 | 2 | C9L |
| H3D | K2 | v-G9 | m-R9 | 8 | J7Q |
| W5S | K1 | v-H7 | m-D5 | 1 | ∅ |

Thông tin công bố của SN-Q7:

- 8 dòng, 8 mã phân biệt.
- Tổng điểm: 4 + 7 + 3 + 6 + 5 + 2 + 8 + 1 = **36**.
- Không có tham chiếu khác ∅ nằm ngoài tập mã của SN-Q7.

### 4.2 Bản chụp đối chiếu SN-Z2 của bên B

| Mã | Loại | Dấu phiên bản | Nhãn nội dung | Điểm | Tham chiếu |
|---|---|---|---|---:|---|
| J7Q | K1 | v-A6 | m-T7 | 4 | ∅ |
| R2M | K2 | v-B4 | m-P4 | 7 | J7Q |
| V8T | K3 | v-J4 | m-B7 | 3 | R2M |
| K4P | K4 | v-D3 | m-X4 | 6 | V8T |
| N6X | K5 | v-F2 | m-W3 | 2 | C9L |
| H3D | K2 | v-G9 | m-R9 | 8 | J7Q |
| O1Z | K4 | v-K6 | m-E2 | 5 | V8T |
| U4B | K1 | v-L8 | m-F8 | 1 | ∅ |

Thông tin công bố của SN-Z2:

- 8 dòng, 8 mã phân biệt.
- Tổng điểm: 4 + 7 + 3 + 6 + 2 + 8 + 5 + 1 = **36**.
- Các dòng được giữ nguyên để phân tích, kể cả khi có tham chiếu không tìm thấy.

Như vậy hai bản chụp có cùng số dòng và cùng tổng điểm. Điều này chỉ vượt qua hai kiểm tra tổng hợp, chưa vượt qua kiểm tra tập mã, phiên bản hay tham chiếu.

## 5. Phân loại chênh lệch theo tập mã

Gọi:

- A là tập mã trong SN-Q7.
- B là tập mã trong SN-Z2.
- M là nhóm có trong A nhưng không có trong B.
- X là nhóm có trong B nhưng không có trong A.
- C là nhóm có mặt ở cả hai bản chụp.

Các biểu thức dưới đây là ký hiệu tập hợp để đọc bằng mắt, không phải mã triển khai:

- M = A ∖ B.
- X = B ∖ A.
- C = A ∩ B.
- A ∪ B = M ∪ X ∪ C.

### 5.1 Kết quả đối chiếu khóa

| Nhóm | Mã | Số lượng | Diễn giải được phép |
|---|---|---:|---|
| M | C9L, W5S | 2 | Kỳ vọng theo SN-Q7 nhưng vắng trong SN-Z2 |
| X | O1Z, U4B | 2 | Có trong SN-Z2 nhưng không thuộc tập kỳ vọng SN-Q7 |
| C | J7Q, R2M, V8T, K4P, N6X, H3D | 6 | Có cùng mã ở cả hai bản chụp |

Hai nhóm M và X không được “bù trừ” cho nhau. Số lượng thiếu 2 và ngoài kỳ vọng 2 không có nghĩa chênh lệch bằng 0.

Cũng không được suy ra O1Z là C9L dưới một tên khác vì cùng loại và cùng 5 điểm. Bài không cung cấp ánh xạ đó. Gộp hai mã sẽ làm mất hai phát hiện độc lập.

Kiểm tra bảo toàn số lượng:

- Số mã A = số mã M + số mã C = 2 + 6 = **8**.
- Số mã B = số mã X + số mã C = 2 + 6 = **8**.
- Số mã trong hợp = 2 + 2 + 6 = **10**.

Nếu bảng kết quả không thỏa các đẳng thức này, cần kiểm tra lại cách phân nhóm hoặc chất lượng đầu vào.

### 5.2 Tách nhóm chung theo trường so sánh

Trong nhóm C, chia tiếp thành ba nhóm không chồng lấn:

| Nhóm | Điều kiện | Kết quả tình huống |
|---|---|---|
| E | Tất cả trường so sánh khớp | J7Q, R2M, N6X, H3D |
| D | Dấu phiên bản khác nhau, bất kể các trường còn lại | V8T |
| K | Dấu phiên bản giống nhau nhưng có trường so sánh khác | K4P |

Phân nhóm D được kiểm tra trước K để một mã không bị đếm ở cả hai nhóm. Với mọi mã trong C, nếu dấu phiên bản giống nhau thì hoặc toàn bộ trường khớp, hoặc có ít nhất một trường không khớp.

Kết quả:

- E có 4 mã.
- D có 1 mã: V8T mang v-C8 và m-Q8 ở A, nhưng v-J4 và m-B7 ở B.
- K có 1 mã: K4P cùng dấu v-D3, nhưng nhãn m-L2 khác m-X4.
- Tổng C = 4 + 1 + 1 = **6**.

Không gọi v-J4 là “bản mới hơn” v-C8. Không gọi nhãn m-X4 là “sai” chỉ vì khác nhãn phía A. Biên bản ghi sự khác biệt và chủ thể có quyền xem xét bằng chứng.

### 5.3 Bảng phân loại hợp nhất

| Phân loại chính | Số mã |
|---|---:|
| Thiếu so với tập kỳ vọng M | 2 |
| Ngoài tập kỳ vọng X | 2 |
| Khớp các trường so sánh E | 4 |
| Khác dấu phiên bản D | 1 |
| Cùng dấu phiên bản nhưng khác trường so sánh K | 1 |
| **Tổng hợp hai bản chụp** | **10** |

Mỗi mã chỉ thuộc một phân loại chính. Đây là nền tảng để báo cáo không bị đếm trùng.

## 6. Kiểm tra tham chiếu là một trục riêng

N6X thuộc E vì toàn bộ các trường trên dòng đều khớp giữa hai bên. Tuy nhiên, trường tham chiếu của N6X là C9L và C9L không có trong SN-Z2.

Vì vậy:

- **Kết quả so sánh dòng N6X:** khớp.
- **Kết quả kiểm tra tham chiếu ở SN-Z2:** không đạt điều kiện của hợp đồng.
- **Nguyên nhân liên quan đã quan sát:** C9L nằm trong nhóm M.
- **Điều chưa được phép kết luận:** nội dung N6X đúng về chuyên môn hoặc được phép sử dụng.

Đánh dấu tham chiếu là cờ bổ sung, không tạo thêm một mã trong tổng hợp 10 mã. Một phát hiện về C9L vắng mặt có thể liên quan đến một cờ trên N6X, nhưng hai điều này không làm số đối tượng tăng lên.

Một điểm cần phân biệt khác: K4P có tham chiếu V8T và V8T hiện diện trong B. Kiểm tra “mã được tham chiếu có mặt” đạt cho liên kết đó. Tuy nhiên V8T thuộc nhóm khác dấu phiên bản, nên sự hiện diện của mã không giải quyết chênh lệch phiên bản. Bài không cung cấp liên kết tới phiên bản cụ thể, vì vậy không được tự suy ra một quan hệ phiên bản sâu hơn.

Nếu hợp đồng cho phép một tham chiếu nằm ngoài phạm vi, cần ghi rõ ngoại lệ đã được phê duyệt. Không tự thêm ngoại lệ sau khi thấy chênh lệch để làm báo cáo trở nên sạch.

## 7. Đọc các chỉ số mà không tạo cảm giác an toàn giả

### 7.1 Các chỉ số có thể báo cáo

| Chỉ số | Giá trị | Giới hạn diễn giải |
|---|---:|---|
| Số dòng A so với B | 8 và 8 | Không chứng minh cùng tập mã |
| Tổng điểm A so với B | 36 và 36 | Không chứng minh không thiếu đối tượng |
| Phủ khóa kỳ vọng | 6/8 = 75% | Chỉ đo sự hiện diện các mã kỳ vọng |
| Khớp trường so với tập kỳ vọng | 4/8 = 50% | Chưa tính điều kiện tham chiếu |
| Khác dấu phiên bản trong nhóm chung | 1/6 | Không cho biết bên nào mới hơn |
| Mâu thuẫn cùng dấu phiên bản trong nhóm chung | 1/6 | Cần xem xét riêng, không thể bỏ qua |
| Dòng có tham chiếu vắng mặt trong B | 1 | Là cờ bổ sung, không cộng vào tổng mã |

Phải ghi mẫu số khi đưa tỷ lệ. “4 mã khớp” tính trên 8 mã kỳ vọng khác với “4 mã khớp trong 6 mã có chung”. Hai câu trả lời phục vụ hai câu hỏi khác nhau.

Không dùng tỷ lệ 50% như một mức an toàn chuyên môn. Bài chỉ đo bình đẳng giữa các trường đồ chơi theo một hợp đồng hành chính.

### 7.2 Vì sao điểm không đủ

Hai mã thiếu C9L và W5S có tổng 6 điểm. Hai mã ngoài kỳ vọng O1Z và U4B cũng có tổng 6 điểm. Tổng điểm vì vậy vẫn bằng 36.

Đây là ví dụ cho thấy tổng hợp có thể che mất danh tính đối tượng. Không được dùng phép trừ 36 − 36 = 0 để tuyên bố “không thiếu”.

Điểm cũng không phải tiền viện phí. Không quy đổi 6 điểm chênh lệch thành khoản người bệnh, bên chi trả hoặc cơ sở phải chịu. Nếu phạm vi nghiệp vụ thực tế có trách nhiệm tài chính, đó phải là một hồ sơ đối chiếu riêng với thẩm quyền và bằng chứng tương ứng, không được suy từ bộ dữ liệu này.

## 8. Luồng xem xét hành chính

Luồng dưới đây mô tả cách tổ chức bằng chứng trong bài tập. Nó không làm thay đổi hai bản chụp và không hướng dẫn phục hồi kết nối.

```mermaid
flowchart TD
    A["Hai bản chụp đồ chơi đã chốt"] --> B{"Hợp đồng so sánh đủ điều kiện?"}
    B -- "Chưa đủ" --> C["Ghi rõ thiếu bằng chứng về phạm vi hoặc khóa"]
    B -- "Đủ" --> D["Phân nhóm M, X và C"]
    D --> E["Tách C thành E, D và K"]
    E --> F["Gắn cờ tham chiếu độc lập"]
    F --> G["Lập biên bản kèm mã và nhãn bản chụp"]
    G --> H{"Đủ bằng chứng để kết luận?"}
    H -- "Chưa đủ" --> I["Giữ phát hiện ở trạng thái chờ xem xét"]
    H -- "Đủ" --> J["Người có thẩm quyền chấp nhận kết luận"]
```

### 8.1 Bảng phân vai

| Vai trò giả lập | Được xem | Được quyết định trong bài | Không được tự làm |
|---|---|---|---|
| Người đối chiếu | Hai bảng mã, nhãn và điểm đã được giao | Phân loại phát hiện theo hợp đồng | Sửa dòng, đổi khóa hoặc suy diễn nội dung thật |
| Chủ sở hữu phạm vi | Tuyên bố phạm vi và danh sách phát hiện liên quan | Xác nhận dữ liệu có thuộc tập kỳ vọng không | Coi mọi mã ngoài kỳ vọng là sai rồi loại bỏ |
| Người rà soát độc lập | Bằng chứng tối thiểu cho từng phát hiện | Kiểm tra tính nhất quán của phân loại và phép đếm | Tạo thêm ánh xạ mã không có bằng chứng |
| Người chấp nhận biên bản | Kết quả tổng hợp và bằng chứng cần thiết | Chấp nhận kết luận hành chính hoặc giữ chờ | Từ biên bản suy ra quyền sử dụng dữ liệu lâm sàng |

Một người có quyền xem biên bản chênh lệch không mặc nhiên có quyền xem hồ sơ người bệnh. Trong tình huống này không có hồ sơ thật để xem; nguyên tắc phân quyền được học qua việc chỉ cấp đủ cột cần thiết cho phép so sánh.

### 8.2 Dữ kiện tối thiểu của một phát hiện

Một dòng phát hiện nên có:

- Mã phát hiện mờ.
- Cặp bản chụp và hợp đồng đang áp dụng.
- Mã đối tượng hoặc liên kết tham chiếu liên quan.
- Phân loại chính và cờ bổ sung, nếu có.
- Giá trị quan sát được ở mỗi bên.
- Phát biểu có giới hạn về điều đã biết.
- Bằng chứng còn thiếu hoặc quyết định cần được xem xét.
- Vai trò chịu trách nhiệm và điều kiện đóng.

Không chép dữ liệu không cần thiết vào biên bản. Với một phát hiện khác nhãn, hai nhãn và danh tính bản chụp đã đủ cho bài tập; không bổ sung thông tin người bệnh hay chi tiết chuyên môn.

## 9. Sản phẩm mẫu: biên bản đối chiếu GAP-MAY-TIM

**Đầu vào:** hợp đồng ở mục 3 và hai bảng bất biến SN-Q7, SN-Z2 ở mục 4. **Đầu ra:** biên bản gồm danh sách phát hiện, kết luận có giới hạn, vai trò xem xét và điều kiện chấp nhận. Quy trình đầu-cuối của tình huống đi từ kiểm tra hợp đồng, phân loại đủ 10 mã, tách cờ tham chiếu, đến rà soát và chấp nhận biên bản; không có bước thay đổi dữ liệu hay kết nối.

### 9.1 Danh sách phát hiện

| Mã phát hiện | Đối tượng | Phân loại | Bằng chứng từ hai bản chụp | Trạng thái kết luận |
|---|---|---|---|---|
| F-Q3 | C9L | M | Có ở SN-Q7, vắng ở SN-Z2 | Thiếu so với tập kỳ vọng |
| F-R8 | W5S | M | Có ở SN-Q7, vắng ở SN-Z2 | Thiếu so với tập kỳ vọng |
| F-S4 | O1Z | X | Vắng ở SN-Q7, có ở SN-Z2 | Ngoài tập kỳ vọng, chưa rõ lý do |
| F-T6 | U4B | X | Vắng ở SN-Q7, có ở SN-Z2 | Ngoài tập kỳ vọng, chưa rõ lý do |
| F-U2 | V8T | D | v-C8 khác v-J4; m-Q8 khác m-B7 | Khác dấu phiên bản, chưa có thứ tự |
| F-V9 | K4P | K | Cùng v-D3; m-L2 khác m-X4 | Mâu thuẫn cùng dấu phiên bản |
| F-W5 | N6X → C9L | Cờ tham chiếu | N6X tham chiếu C9L; B không có C9L | Chưa đạt điều kiện tham chiếu của B |

Bảy dòng phát hiện không có nghĩa có bảy đối tượng khác nhau bị thiếu. Hai dòng là thiếu so với kỳ vọng; một dòng là cờ liên kết của một đối tượng đã khớp trường. Báo cáo phải giữ rõ đơn vị đếm.

### 9.2 Kết luận mẫu

“Đã đối chiếu SN-Q7 và SN-Z2 trong phạm vi giả lập của GAP-MAY-TIM. Mỗi bản chụp có 8 mã phân biệt và 36 điểm không quy đổi. Hợp hai tập gồm 10 mã: 2 mã thiếu so với kỳ vọng, 2 mã ngoài kỳ vọng, 4 mã khớp trường, 1 mã khác dấu phiên bản và 1 mã cùng dấu phiên bản nhưng khác trường so sánh. Ngoài ra có 1 cờ tham chiếu trên N6X liên quan đến C9L vắng mặt ở SN-Z2. Chưa đủ điều kiện kết luận hai bản chụp tương đương theo hợp đồng.”

Kết luận này không khẳng định nguyên nhân của GAP-MAY-TIM. Hai bản chụp chỉ thể hiện trạng thái đã chốt, không cho biết lịch sử truyền nhận, thời điểm thay đổi hoặc trách nhiệm gây ra chênh lệch.

### 9.3 Vì sao chọn thiết kế này

1. **Khóa trước, tổng hợp sau:** mỗi mã nằm trong một nhóm chính giúp thấy C9L và W5S còn thiếu dù hai tổng đều là 36. Cách này giữ dấu riêng của O1Z, U4B thay vì bù trừ theo điểm.
2. **Ưu tiên phân loại D trước K:** V8T chỉ được đếm một lần dù cả phiên bản và nhãn đều khác; K4P được giữ thành mâu thuẫn cùng phiên bản. Nhờ vậy bảng phân nhóm vẫn bảo toàn 10 mã.
3. **Tham chiếu là cờ độc lập:** N6X vẫn thuộc E ở trục so trường, nhưng có cờ về C9L ở trục liên kết. Hai kết quả cùng tồn tại mà không biến hợp hai tập thành 11 mã.
4. **Tách chấp nhận biên bản khỏi tương đương dữ liệu:** người rà soát có thể chấp nhận phép phân tích đúng và đồng thời giữ kết luận chưa tương đương. Không tạo áp lực sửa bằng chứng chỉ để đóng báo cáo.

### 9.4 Quyết định xem xét và nhánh ngoại lệ

| Nhóm bằng chứng | Vai trò xem xét giả lập | Kết luận hiện tại và điều kiện ghi nhận hoàn tất |
|---|---|---|
| F-Q3, F-R8, F-S4, F-T6 | Chủ sở hữu phạm vi | Xác nhận đúng kỳ vọng và tình trạng hiện diện; chưa có lời giải thích ngoài bằng chứng hai bảng |
| F-U2, F-V9 | Người rà soát độc lập | Ghi đủ hai dấu phiên bản hoặc hai nhãn, không chọn bản đúng; giữ chờ nếu cần bằng chứng về quan hệ phiên bản |
| F-W5 | Người rà soát độc lập | Ghi rõ N6X khớp trường nhưng C9L vắng ở SN-Z2; không nhân đôi số đối tượng |
| Biên bản tổng hợp | Người chấp nhận biên bản | Chấp nhận phân tích khi đủ tiêu chí mục 10.1; kết luận hai bản chụp chưa tương đương vẫn được giữ nguyên |

**Ngoại lệ về phạm vi:** nếu một tuyên bố kèm theo cho biết SN-Z2 chỉ là phần được xem, dừng kết luận “thiếu so với tập kỳ vọng của toàn phạm vi”. Biên bản phải chuyển sang “chưa đủ bằng chứng về phạm vi/tính đầy đủ”, giữ các quan sát có giới hạn và không tự xin thêm hồ sơ. Đây là nhánh đánh giá bằng chứng, không phải một cách làm cho hai bảng khớp.

| Tiêu chí chấp nhận tình huống | Given | When | Then |
|---|---|---|---|
| AC-Q2 | Hai bảng đầy đủ theo hợp đồng đã nêu | Rà soát phân loại chính | M=2, X=2, E=4, D=1, K=1; tổng là 10 mã |
| AC-R7 | N6X thuộc E và tham chiếu C9L | Rà soát liên kết ở SN-Z2 | Ghi một cờ tham chiếu; E vẫn có 4 mã, tổng hợp vẫn có 10 mã |
| AC-S3 | Mỗi bảng đều có 8 mã và 36 điểm | Rà soát kết luận | Không kết luận tương đương từ hai tổng; giữ rõ các nhóm chênh lệch |
| AC-T8 | Tuyên bố đầy đủ của một bảng chưa được cung cấp | Rà soát phạm vi | Kết luận về tính đầy đủ ở trạng thái chờ; không gán nguyên nhân mất dữ liệu |

### 9.5 Tự kiểm chứng biên bản mẫu

Phần này củng cố tình huống chính, không tính là một bài thực hành độc lập. Không nhìn phần biên bản mẫu, hãy dùng hai bảng SN-Q7 và SN-Z2 để:

1. Liệt kê M, X và C.
2. Phân C thành E, D và K.
3. Kiểm tra ba đẳng thức bảo toàn số lượng.
4. Viết một câu giải thích vì sao 36 điểm bằng nhau không chứng minh không thiếu.
5. Chỉ ra mã khớp trường nhưng không đạt điều kiện tham chiếu.

<details>
<summary>Gợi ý kiểm chứng tình huống chính</summary>

- M = {C9L, W5S}; X = {O1Z, U4B}.
- C = {J7Q, R2M, V8T, K4P, N6X, H3D}.
- E = {J7Q, R2M, N6X, H3D}; D = {V8T}; K = {K4P}.
- 8 = 2 + 6; 8 = 2 + 6; 10 = 2 + 2 + 6.
- Hai mã thiếu cộng 6 điểm; hai mã ngoài kỳ vọng cũng cộng 6 điểm, nên tổng điểm bằng nhau dù tập mã khác nhau.
- N6X khớp trường nhưng tham chiếu C9L không hiện diện ở B; cần kiểm tra trục tham chiếu riêng thay vì chỉ nhìn E.

</details>

## 10. Điều kiện đóng phát hiện và chấp nhận đối chiếu

Cần phân biệt:

- **Đã ghi nhận:** phát hiện có mã, bằng chứng và phân loại.
- **Đã có kết luận:** người có thẩm quyền đã xác nhận cách giải thích.
- **Đã đóng phát hiện:** thỏa điều kiện đóng được quy định, có lưu vết quyết định.
- **Hai bản chụp tương đương:** thỏa toàn bộ tiêu chí bình đẳng của hợp đồng.

Một phát hiện có thể đóng vì chủ sở hữu phạm vi xác nhận đối tượng không thuộc kỳ vọng theo một hợp đồng khác được phê duyệt. Việc đó không biến hai bản chụp gốc thành bằng nhau. Không sửa âm thầm hợp đồng cũ để làm mất dấu phát hiện ban đầu.

### 10.1 Tiêu chí chấp nhận biên bản của bài tập

Biên bản được chấp nhận khi:

1. Nhận diện đúng SN-Q7, SN-Z2 và GAP-MAY-TIM.
2. Nêu rõ phạm vi, tính bất biến và giả định dùng chung khóa.
3. Đưa đủ 10 mã vào đúng một phân loại chính.
4. Giữ cờ tham chiếu của N6X riêng với phép đếm phân loại.
5. Tính đúng hai tổng 36 điểm, hai tập 8 mã và tập hợp 10 mã.
6. Không suy đoán thứ tự phiên bản hoặc gộp C9L với O1Z.
7. Kết luận chưa tương đương và nêu rõ giới hạn bằng chứng.
8. Không chứa dữ liệu thật hoặc đề xuất thay đổi dữ liệu, quyết định chuyên môn hay thanh toán.

Chấp nhận **biên bản phân tích đúng** vẫn có thể đi kèm kết luận **hai bản chụp chưa tương đương**. Không ép người học “làm cho khớp” để đạt bài.

### 10.2 Nếu có bằng chứng bổ sung

Trong một lần xem xét tiếp theo, nếu được cung cấp một cặp bản chụp giả lập mới đã chốt, phải ghi thành phép đối chiếu mới với danh tính bản chụp riêng. Giữ nguyên biên bản gốc để thấy kết luận nào dựa trên bộ bằng chứng nào.

Bài này không yêu cầu và không thực hiện bước tạo bản chụp mới. Không dùng giả định về dữ liệu tương lai để đóng phát hiện hiện tại.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong tình huống | Cách sửa lập luận |
|---|---|---|
| Chỉ so 8 dòng với 8 dòng | Bỏ sót C9L và W5S vắng mặt | So khóa rồi mới so trường |
| Chỉ so tổng 36 điểm | Hai nhóm 6 điểm che lấp nhau | Giữ mã đối tượng và từng nhóm chênh lệch |
| Coi O1Z là C9L vì cùng loại, cùng điểm | Tự tạo ánh xạ và làm mất dấu chênh lệch | Giữ hai mã riêng khi chưa có ánh xạ được phê duyệt |
| Xem v-J4 là mới hơn v-C8 | Chọn bên đúng dựa trên hình thức mã | Chỉ ghi khác phiên bản; cần bằng chứng về quan hệ phiên bản |
| Bỏ qua K4P vì cùng v-D3 | Không phát hiện mâu thuẫn nhãn nội dung | So đủ các trường đã thống nhất |
| Gọi N6X là hoàn toàn đạt vì thuộc E | Bỏ qua C9L không hiện diện | Tách khớp trường khỏi điều kiện tham chiếu |
| Cộng cờ tham chiếu vào tổng 10 mã | Đếm trùng đối tượng | Báo cáo số mã và số phát hiện thành hai chỉ số |
| Kết luận bên B làm mất dữ liệu | Gán nguyên nhân từ hai trạng thái tĩnh | Chỉ kết luận vắng mặt trong phạm vi bản chụp |
| Xin quyền xem toàn bộ hồ sơ để so mã | Vượt nhu cầu của phép đối chiếu | Dùng dữ liệu tối thiểu đã được giao |
| Thay dữ liệu gốc cho khớp | Mất bằng chứng và vượt phạm vi bài | Giữ bản chụp bất biến, chỉ lập biên bản |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với GAP-MAY-TIM. Mọi bảng đều là bản chụp giả lập đã chốt; mọi điểm đều là điểm học tập không quy đổi. Chỉ lập kết quả trên giấy, không sửa dữ liệu hoặc thực hiện hành động trên hệ thống.

### Bài tập 1: Đếm khóa và ghi đúng mẫu số

Hai bản chụp SN-C6 và SN-D8 được tuyên bố đầy đủ trong cùng phạm vi, dùng chung khóa. Mỗi mã có đúng một dòng; không có tham chiếu. Các cột trong bảng là toàn bộ trường cần so sánh.

| Bản chụp | Mã | Dấu phiên bản | Nhãn nội dung | Điểm |
|---|---|---|---|---:|
| SN-C6 | A3T | v-M4 | m-S2 | 2 |
| SN-C6 | E8Y | v-N9 | m-T5 | 3 |
| SN-C6 | G5W | v-P6 | m-U7 | 4 |
| SN-D8 | A3T | v-M4 | m-S2 | 2 |
| SN-D8 | G5W | v-P6 | m-U7 | 4 |

Lấy SN-C6 làm tập kỳ vọng. Lập các tập M, X, E, D, K; tính số mã hợp, hai tổng điểm và tỷ lệ phủ khóa kỳ vọng có ghi mẫu số. Viết một câu kết luận về tính tương đương trong phạm vi bài.

### Bài tập 2: Một cặp bản chụp đồ chơi khác

Hợp đồng của bài tập này quy định hai bên dùng chung khóa, mỗi bảng đầy đủ trong phạm vi công bố, không có tham chiếu và mọi trường trong bảng đều được so sánh. Điểm vẫn không quy đổi.

Bản chụp SN-P4:

| Mã | Dấu phiên bản | Nhãn nội dung | Điểm |
|---|---|---|---:|
| B7N | v-R2 | m-C4 | 2 |
| D4Q | v-S8 | m-F6 | 4 |
| F9M | v-T3 | m-J7 | 6 |

Bản chụp SN-H6:

| Mã | Dấu phiên bản | Nhãn nội dung | Điểm |
|---|---|---|---:|
| B7N | v-R2 | m-C4 | 2 |
| D4Q | v-S8 | m-K5 | 4 |
| L2V | v-U9 | m-N3 | 6 |

Yêu cầu:

- Xác định các nhóm M, X, E, D và K nếu SN-P4 là tập kỳ vọng.
- Tính số mã mỗi bảng, số mã hợp và tổng điểm.
- Viết kết luận chỉ trong hai câu, không chỉ định thao tác sửa dữ liệu.

### Bài tập 3: Bằng chứng chưa đủ

Một tình huống khác cho biết bảng của bên B chỉ chứa những mã người rà soát được quyền xem. Bài không cung cấp tuyên bố bảng này đầy đủ so với phạm vi của A.

Hãy trả lời:

- Có thể gọi mọi mã A ∖ B là “dữ liệu bị mất” không?
- Cần ghi trạng thái nào cho kết luận về tính đầy đủ?
- Cần làm rõ điều kiện gì trước khi tiếp tục suy luận về thiếu đối tượng?

Sản phẩm nộp là ba câu trả lời kèm một phát biểu giới hạn quyền xem; không cần và không được bổ sung dữ liệu ngoài đề.

### Bài tập 4: Thiết kế biên bản có hai trục kiểm tra

Hai bản chụp SN-F2 và SN-G9 dưới đây đầy đủ trong phạm vi công bố, bất biến, dùng chung khóa và mỗi mã chỉ có một dòng ở mỗi bảng. So tất cả trường, ưu tiên D trước K. Mọi tham chiếu khác ∅ phải có trong chính bản chụp; không có ngoại lệ ngoài phạm vi.

| Bản chụp | Mã | Dấu phiên bản | Nhãn nội dung | Điểm | Tham chiếu |
|---|---|---|---|---:|---|
| SN-F2 | P7J | v-A3 | m-B8 | 2 | ∅ |
| SN-F2 | Q4V | v-C6 | m-D2 | 3 | P7J |
| SN-F2 | S9H | v-E5 | m-F7 | 5 | Q4V |
| SN-F2 | T2K | v-G4 | m-H9 | 7 | P7J |
| SN-G9 | P7J | v-A3 | m-B8 | 2 | ∅ |
| SN-G9 | S9H | v-E5 | m-F7 | 5 | Q4V |
| SN-G9 | T2K | v-J8 | m-K3 | 7 | P7J |
| SN-G9 | U6N | v-L2 | m-M6 | 3 | P7J |

Lấy SN-F2 làm tập kỳ vọng. Nộp: (a) bảng phân loại đủ các mã trong hợp và cờ tham chiếu tách riêng; (b) hai tổng điểm, ba đẳng thức bảo toàn và tỷ lệ khớp trường trên tập kỳ vọng; (c) biên bản ngắn có vai trò rà soát, trạng thái kết luận, điều kiện chấp nhận biên bản; (d) hai tiêu chí Given–When–Then chống đếm trùng và chống suy diễn phiên bản. Không quyết định bên nào đúng, không đề xuất ghi đè hoặc thay đổi bản chụp.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bốn bài thực hành</summary>

**Bài tập 1**

- M={E8Y}; X rỗng; E={A3T, G5W}; D và K rỗng. C có hai mã, vì cả hai đều khớp mọi trường.
- Số mã SN-C6 là 3, SN-D8 là 2, hợp là 3; 3=1+2, 2=0+2, 3=1+0+2. Tổng điểm lần lượt là 9 và 6.
- Phủ khóa kỳ vọng là 2/3. Kết luận: “Hai bản chụp chưa tương đương theo hợp đồng vì E8Y thuộc kỳ vọng nhưng vắng trong SN-D8.” Không suy ra nguyên nhân của sự vắng mặt.

**Bài tập 2**

- M = {F9M}; X = {L2V}; E = {B7N}; D rỗng; K = {D4Q}. D4Q được xếp K vì phiên bản giống nhau nhưng nhãn khác.
- Mỗi bảng có 3 mã, hợp có 4 mã; mỗi bảng có 12 điểm. Các đẳng thức là 3=1+2, 3=1+2 và 4=1+1+2.
- Kết luận mẫu: “Hai bản chụp cùng có 3 mã và 12 điểm nhưng chưa tương đương theo hợp đồng. Có 1 mã thiếu so với kỳ vọng, 1 mã ngoài kỳ vọng và 1 mã cùng dấu phiên bản nhưng khác nhãn nội dung.” Tổng điểm bằng nhau không triệt tiêu ba phát hiện theo khóa và nhãn.

**Bài tập 3**

- Không thể gọi mọi mã A ∖ B là “dữ liệu bị mất”. Sự vắng mặt trong bảng bị giới hạn theo quyền xem không đủ chứng minh thiếu ở toàn hệ thống.
- Ghi “chưa đủ bằng chứng về phạm vi/tính đầy đủ”, bởi chưa biết bảng B có đại diện cho cùng tập kỳ vọng hay không.
- Cần làm rõ phạm vi và tuyên bố đầy đủ bằng bằng chứng phù hợp với quyền truy cập. Không tự mở rộng quyền xem hoặc suy ra nội dung bị che; bản thân quyền xem hạn chế là giới hạn của kết luận, không phải căn cứ xin toàn bộ hồ sơ.

**Bài tập 4**

| Mã | Phân loại chính | Cờ bổ sung ở SN-G9 | Lý do |
|---|---|---|---|
| P7J | E | Không | Mọi trường khớp và không có tham chiếu |
| Q4V | M | Không áp dụng cho dòng vắng | Có ở SN-F2, vắng ở SN-G9 |
| S9H | E | Tham chiếu Q4V vắng | Mọi trường trên dòng khớp nhưng điều kiện liên kết không đạt |
| T2K | D | Không | Khác dấu phiên bản; ghi kèm khác nhãn nhưng không xếp thêm K |
| U6N | X | Không | Chỉ có ở SN-G9, tham chiếu P7J hiện diện |

- M={Q4V}; X={U6N}; C={P7J, S9H, T2K}; E={P7J, S9H}; D={T2K}; K rỗng. Mỗi bảng có 4 mã và 17 điểm, hợp có 5 mã; 4=1+3, 4=1+3, 5=1+1+3. Khớp trường theo tập kỳ vọng là 2/4=50%, chưa xét điều kiện tham chiếu.
- Biên bản mẫu: “SN-F2 và SN-G9 chưa tương đương: M=1, X=1, E=2, D=1, K=0; có một cờ tham chiếu trên S9H. Người rà soát độc lập kiểm tra đủ 5 mã và cờ riêng; chủ sở hữu phạm vi xem xét M/X; người chấp nhận chỉ xác nhận biên bản khi đủ bằng chứng và giới hạn, không xác nhận hai bảng tương đương.” Cách phân vai giữ kết luận ở đúng mức bằng chứng được giao.
- Given S9H khớp trường và Q4V vắng ở SN-G9; When rà soát liên kết; Then S9H thuộc E kèm một cờ, tổng hợp vẫn là 5 mã. Điều này ngăn cờ bị cộng thành đối tượng thứ sáu.
- Given T2K có v-G4 và v-J8; When lập kết luận phiên bản; Then chỉ ghi khác dấu phiên bản, không suy v-J8 mới hơn. Đề không cung cấp quan hệ thứ tự để kết luận mạnh hơn.

</details>

## Câu hỏi tự kiểm tra

1. “Thiếu so với kỳ vọng” khác “đã bị xóa” ở mức bằng chứng nào?
2. Vì sao phải xác định không gian khóa trước khi so hai tập mã?
3. Hai bảng có cùng tập mã và cùng tổng điểm đã đủ tương đương chưa? Vì sao?
4. Một mã có thể vừa thuộc E vừa có cờ tham chiếu không? Hai thông tin trả lời hai câu hỏi nào?
5. Vì sao phải ưu tiên D trước K khi cả dấu phiên bản và nhãn cùng khác?
6. Một phát hiện đã được đóng có khiến hai bản chụp gốc trở thành tương đương không?
7. Người được xem biên bản có mặc nhiên được xem hồ sơ người bệnh hoặc phân bổ viện phí từ điểm không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

1. Thiếu so với kỳ vọng là sự vắng mặt quan sát được trong bản chụp và phạm vi đã chốt. “Đã bị xóa” còn là kết luận về lịch sử thay đổi; hai trạng thái tĩnh không cung cấp bằng chứng lịch sử đó.
2. Cùng hình thức mã chưa chắc cùng đối tượng giữa hai bên. Phải có quy ước chung hoặc ánh xạ được phê duyệt, nếu không phép hiệu chỉ so chuỗi ký tự mà chưa chứng minh chênh lệch đối tượng.
3. Chưa đủ: còn phải so từng trường đã thống nhất và các điều kiện tham chiếu. Tổng hợp không phát hiện mọi khác biệt trên từng dòng.
4. Có. E trả lời các trường của cùng mã có khớp hay không; cờ tham chiếu trả lời mã được liên kết có hiện diện theo hợp đồng hay không. Không cộng cờ thành một mã mới.
5. Hai nhóm chính phải không chồng lấn để kiểm tra bảo toàn số lượng. Chọn D trước giữ mã khác phiên bản trong một nhóm; khác nhãn vẫn được ghi làm bằng chứng đi kèm.
6. Không. Đóng phát hiện là quyết định có lưu vết theo điều kiện xem xét; tính tương đương vẫn phụ thuộc các bảng gốc và hợp đồng gốc. Hợp đồng khác phải được nhận diện riêng, không viết lại kết luận cũ.
7. Không. Quyền xem biên bản chỉ bao phủ bằng chứng được giao; các điểm không có giá trị quy đổi thành khoản người bệnh, bên chi trả hoặc cơ sở phải chịu. Không có cơ sở cho hành động xem hồ sơ hay tài chính.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng danh tính hai bản chụp, tập kỳ vọng và tính bất biến của đầu vào.
- [ ] Xác nhận cùng phạm vi, tuyên bố đầy đủ và giới hạn quyền xem trước khi kết luận thiếu.
- [ ] Kiểm tra khóa phân biệt trong từng bảng và cơ sở dùng chung không gian mã.
- [ ] Nêu đủ các trường cần so sánh cùng quy ước dấu phiên bản, nhãn mờ và điểm không quy đổi.
- [ ] Đưa mỗi mã của hợp hai tập vào đúng một nhóm M, X, E, D hoặc K.
- [ ] Kiểm tra ba đẳng thức bảo toàn và ghi rõ mẫu số cho từng tỷ lệ.
- [ ] Ghi cờ tham chiếu riêng; không cộng cờ vào số đối tượng và không bỏ qua vì dòng thuộc E.
- [ ] Giữ cả hai giá trị khi có chênh lệch, không xếp thứ tự mới cũ từ hình thức mã.
- [ ] Gắn vai trò xem xét và điều kiện chấp nhận biên bản; phân biệt đóng phát hiện với tương đương dữ liệu.
- [ ] Ghi “chưa đủ bằng chứng” khi thiếu phạm vi hoặc quan hệ khóa; không tự tạo ánh xạ.
- [ ] Giữ đầu ra ở biên bản hành chính giả lập, không có hồ sơ thật, quyết định chuyên môn, tài chính hoặc thao tác hệ thống.

## Tóm tắt

Đối chiếu sau một khoảng gián đoạn bắt đầu từ việc chốt phạm vi và bằng chứng, không bắt đầu từ giả định phải làm cho hai bên giống nhau. Với các bản chụp đồ chơi đã chốt, cần đối chiếu khóa, đối chiếu trường và kiểm tra tham chiếu như các lớp riêng.

Trong GAP-MAY-TIM, bằng nhau về 8 dòng và 36 điểm vẫn đi kèm 2 mã thiếu so với kỳ vọng, 2 mã ngoài kỳ vọng, 2 mã chung có khác biệt và 1 cờ tham chiếu. Kết quả đúng là một biên bản đầy đủ và có giới hạn, giữ nguyên dữ liệu gốc, không phải một hành động chỉnh sửa hoặc quyết định sử dụng dữ liệu y tế.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu khái niệm và bối cảnh quản trị; bộ dữ liệu, nhóm M/X/E/D/K và tiêu chí chấp nhận trong bài là thiết kế học tập riêng, không phải yêu cầu nguyên văn của các nguồn.

1. [HL7 FHIR R4, Base Resource Definitions: Resource Identity và Resource Metadata](https://hl7.org/fhir/R4/resource.html). Tra cứu định danh tài nguyên và dấu phiên bản; tài liệu nêu không được suy thứ tự mới cũ từ thứ tự chữ hoặc số của versionId. Bài chỉ vận dụng nguyên tắc nhận diện, không trình bày triển khai.
2. [W3C, Data on the Web Best Practices: Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/). Tra cứu mô tả tính đầy đủ, tính nhất quán và chỉ số chất lượng gắn với phạm vi; đây là Working Group Note, không phải chứng nhận dữ liệu y tế đạt yêu cầu sử dụng.
3. [ONC, 2025 SAFER Guide: Contingency Planning](https://healthit.gov/resources/2025-safer-guide-contingency-planning/). Trang tài liệu chính thức để tra cứu bối cảnh quản trị khi thông tin y tế bị gián đoạn; bài giới hạn ở rà soát bằng chứng của các bản chụp hành chính đã chốt.
