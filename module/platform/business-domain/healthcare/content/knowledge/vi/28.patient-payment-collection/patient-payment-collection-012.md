# Đóng bảng kê khi có đủ bằng chứng thanh toán và phân bổ hợp lệ

> **Trọng tâm:** Một bảng kê chỉ được đóng trong sổ theo dõi hành chính giả lập khi đúng phiên bản chi phí, đúng phần trách nhiệm của từng bên, có bằng chứng thanh toán đã được bộ phận độc lập xác minh và mọi khoản phân bổ trong phạm vi đều giải thích được. **Nguyên tắc cốt lõi:** Tổng tiền bằng nhau chưa đủ để kết luận; từng nguồn tiền, từng bên chịu phí và mọi khoản còn mở phải được đối chiếu riêng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt bảng kê, dòng phí, nghĩa vụ phân chia theo bên chịu phí, bằng chứng thanh toán và bản ghi phân bổ.
2. Lập danh sách điều kiện đóng cho một bảng kê có nhiều bên chịu phí mà không coi khoản dự kiến bảo hiểm trả là tiền đã nhận.
3. Tính số còn phải đối chiếu theo từng bên, nhận diện thu thừa, hoàn tiền còn chờ và một bằng chứng bị dùng trùng.
4. Mô tả việc đóng một phiên bản bảng kê và điều chỉnh sau đóng mà vẫn giữ lịch sử.
5. Viết tiêu chí nghiệm thu cho các tình huống hủy dịch vụ đã thu tiền, gộp hồ sơ trùng, lịch hẹn trùng và điều chỉnh kết quả.

Bài thuộc chương **Thu tiền**, tập trung vào phân tích nghiệp vụ vận hành cơ sở y tế. Kiến thức BA nền tảng đã có trong BUSINESS_ANALYSIS không được trình bày lại ở đây.

Toàn bộ mã, số tiền, vai trò và quy tắc dưới đây là dữ liệu học tập tự đặt. “Đóng” chỉ có nghĩa là chốt một phiên bản bảng kê trong mô hình sổ hành chính nội bộ, không xác nhận giao dịch thực, không thay thế kế toán, hóa đơn pháp lý hay xác định quyền lợi bảo hiểm. Bài không hướng dẫn thực hiện thanh toán, xác thực kỹ thuật với bên cung cấp thanh toán hoặc ra quyết định pháp lý, tài chính hay chuyên môn y tế.

**Trạng thái thu tiền và đóng bảng kê tuyệt đối không được dùng làm điều kiện cho tiếp nhận, cấp cứu, chăm sóc, nhập viện, quyết định chuyên môn hoặc xuất viện.** Mọi nhánh chờ trong bài chỉ áp dụng cho công việc đối chiếu hành chính.

## 1. Đóng cái gì, trong phạm vi nào?

### 1.1. Chọn phạm vi trước khi kiểm tra số dư

Trong bài, bảng kê `BKE-012` là tập dòng phí thuộc một lượt khám giả lập. Phạm vi đóng là **toàn bộ nghĩa vụ của các bên trên phiên bản bảng kê được chọn**, bao gồm xử lý khoản thu thừa và hoàn tiền liên quan.

Cần ghi rõ:

- Mã bảng kê và phiên bản.
- Hồ sơ người bệnh, lượt khám và các dòng phí thuộc bảng kê.
- Đơn vị tiền tệ, quy tắc làm tròn đã được duyệt cho tình huống.
- Danh sách bên chịu phí và phiên bản phân chia trách nhiệm.
- Mốc dữ liệu được dùng để đối chiếu.
- Những khoản thuộc bảng kê khác, nếu xuất hiện trong cùng bằng chứng thu gộp.

Nếu người bệnh đã hoàn tất phần của mình nhưng phần bảo hiểm chưa có tiền được xác minh, có thể ghi **“phần người bệnh đã đối chiếu đủ”**. Không được đổi nhãn đó thành **“toàn bộ bảng kê đã đóng”**.

Tương tự, đóng bảng kê không có nghĩa là đóng quỹ ca, chốt toàn bộ lô thu gộp, đóng hồ sơ người bệnh, kết thúc lượt khám hoặc kết thúc toàn bộ công nợ của một tổ chức.

### 1.2. Giữ các đối tượng nghiệp vụ tách biệt

| Đối tượng | Câu hỏi nghiệp vụ | Không được suy ra tự động |
|---|---|---|
| Hồ sơ người bệnh | Những dữ liệu hành chính nào cùng thuộc một người trong mô hình? | Có cùng tên là được gộp hồ sơ hoặc gộp tiền |
| Lịch hẹn | Có một yêu cầu đặt chỗ cho khoảng thời gian nào? | Có lịch hẹn là đã phát sinh phí |
| Lượt khám | Các hoạt động nghiệp vụ nào cùng thuộc một lần sử dụng dịch vụ? | Lượt khám kết thúc là bảng kê đã thanh toán |
| Chỉ định dịch vụ | Dịch vụ nào đã được yêu cầu, đổi hoặc hủy theo đầu vào được duyệt? | Mọi chỉ định đều được thu tiền hoặc đã có kết quả |
| Kết quả | Bản kết quả nào đang có hiệu lực, bản nào đã được thay thế? | Sửa kết quả là tự sinh thêm phí hoặc tự hoàn tiền |
| Bảng kê và dòng phí | Những khoản nào được đưa vào phạm vi tính phí của phiên bản này? | Có bảng kê là đã có tiền |
| Phân chia trách nhiệm | Mỗi bên chịu bao nhiêu theo quyết định hành chính đã duyệt? | Bảo hiểm dự kiến chịu là bảo hiểm đã trả |
| Bằng chứng thanh toán | Khoản tiền nào đã có kết luận xác minh độc lập phù hợp? | Có ảnh chụp hoặc lời thông báo là đủ đóng |
| Phân bổ | Phần nào của bằng chứng được gắn với dòng phí và bên chịu phí nào? | Đúng tổng tiền là đúng người, đúng dòng và đúng phiên bản |

HL7 FHIR R4 mô tả Invoice như tài liệu tập hợp các khoản tính phí và giá để phục vụ lập hóa đơn. Đây là tài liệu tham khảo để hiểu ranh giới giữa khoản tính phí và thanh toán; không phải quy định bắt buộc cho bảng kê nội bộ trong bài. [HL7 FHIR R4: Invoice](https://hl7.org/fhir/R4/invoice.html).

## 2. Đầu vào bằng chứng được xem như một “hộp kín”

### 2.1. Độc lập với người đề nghị đóng

Bài **không thực hiện và không mô tả cách xác thực thanh toán thực tế**. Bộ phận được giao xác minh độc lập cung cấp một kết luận chỉ đọc. Người lập bảng kê, người phân bổ và người đề nghị đóng không được tự đặt kết luận “đã xác minh” cho khoản mình muốn sử dụng.

Một đầu vào học tập có thể được trình bày như sau:

| Thông tin tối thiểu | Ví dụ giả lập | Mục đích |
|---|---|---|
| Mã tham chiếu bằng chứng | EVD-NB-01 | Truy vết tới đầu vào xác minh được phép xem |
| Kết luận độc lập | Đủ điều kiện đối chiếu tại mốc kiểm tra | Phân biệt với trạng thái đang chờ |
| Số tiền, tiền tệ | 1.400.000 VND | Giới hạn số tiền được giải thích |
| Phạm vi nhận tiền | Đơn vị thu giả lập CS-MO-PHONG | Không dùng tiền của đơn vị khác |
| Chủ thể nộp và quan hệ hành chính đã xác nhận | Bên nộp hộ hợp lệ cho NB-MP-012 | Tách người nộp tiền khỏi bên chịu phí |
| Tham chiếu giao dịch nghiệp vụ | Khoản thu liên quan BKE-012 | Hỗ trợ đối chiếu đúng đối tượng |
| Người/bộ phận xác minh và mốc kết luận | Vai trò XV-DOC-LAP, mốc K1 | Chỉ rõ nguồn kết luận |
| Hạn chế hoặc thay đổi đã biết | Không có thông báo thay thế tại K1 | Không bỏ qua thông tin mâu thuẫn hiện có |

Các tên trạng thái này là nhãn trong bài, không phải trạng thái chuẩn ngân hàng hay một giao thức thanh toán. Không dùng số tài khoản, thông tin thẻ, dữ liệu người bệnh thật hoặc nội dung bí mật xác thực.

“Đủ điều kiện đối chiếu tại K1” cũng không có nghĩa là bất biến vĩnh viễn. Nếu sau đó xuất hiện đầu vào thay thế hoặc mâu thuẫn, phải mở hồ sơ điều chỉnh hành chính có lưu vết.

### 2.2. Phân loại thông tin trước khi sử dụng

| Thông tin nhận được | Xử lý trong mô hình |
|---|---|
| Người nộp cho biết đã trả, hoặc có ảnh chụp | Ghi nhận yêu cầu đối chiếu, chưa tăng tiền đủ điều kiện phân bổ |
| Có thông báo khoản tiền dự kiến đến | Theo dõi chờ xác minh, chưa dùng để đóng |
| Quyết định về phần bảo hiểm chịu | Cập nhật trách nhiệm khi đúng thẩm quyền; chưa ghi thành tiền đã nhận |
| Bằng chứng độc lập đủ điều kiện, đúng phạm vi | Được đưa vào tập tiền có thể phân bổ |
| Bằng chứng đang có tranh chấp, bị thay thế hoặc chưa xác định đối tượng | Tách hàng chờ xử lý; không đưa vào số đã đủ |
| Hai bản hiển thị của cùng một bằng chứng | Một nguồn tiền, không phải hai khoản thu |

FHIR R4 phân biệt PaymentNotice, ClaimResponse và PaymentReconciliation: thông báo thanh toán, phản hồi về phần được chi trả và đối chiếu phân bổ là các khái niệm khác nhau. Đặc biệt, phản hồi chấp thuận của bên chi trả không tự chứng minh tiền đã được thanh toán. Quy tắc “chỉ dùng kết luận xác minh độc lập” là lựa chọn kiểm soát của tình huống học tập này. [HL7 FHIR R4: PaymentNotice](https://hl7.org/fhir/R4/paymentnotice.html).

## 3. Phân bổ hợp lệ phải trả lời được những câu hỏi nào?

### 3.1. Phân chia trách nhiệm và phân bổ tiền là hai lớp

- **Phân chia trách nhiệm:** Trong 1.200.000 VND của dòng DV-A, người bệnh chịu 400.000 VND và bảo hiểm chịu 800.000 VND theo dữ kiện đã duyệt.
- **Phân bổ tiền:** Từ bằng chứng nào có 400.000 VND gắn vào phần người bệnh của DV-A? Từ bằng chứng nào có 800.000 VND gắn vào phần bảo hiểm của cùng dòng?

Tiền được người nộp hộ chuyển tới không tự biến người nộp hộ thành bên chịu phí. Một khoản đến từ bảo hiểm cũng không tự được dùng để bù phần người bệnh nếu chưa có cơ sở hành chính được duyệt cho sự thay đổi đó.

### 3.2. Điều kiện của một bản ghi phân bổ

Mỗi bản ghi cần đủ thông tin để biết:

1. Nguồn bằng chứng nào đang được dùng, số tiền nguồn là bao nhiêu.
2. Bảng kê, phiên bản, dòng phí và bên chịu phí đích là gì.
3. Số tiền phân bổ và tiền tệ.
4. Căn cứ phân chia trách nhiệm đang có hiệu lực.
5. Ai lập, ai kiểm tra, ở mốc nào.
6. Bản ghi đang có hiệu lực hay đã bị đảo bằng bản ghi điều chỉnh nào.

Một phân bổ chỉ hợp lệ khi đúng phạm vi quyền truy cập; dòng phí còn hợp lệ; nguồn tiền đã được xác minh; không vượt tiền nguồn; không vượt trách nhiệm đích; không dùng trùng; không có mâu thuẫn chưa giải quyết.

Không được:

- Gắn tiền của lượt khám khác chỉ vì cùng hồ sơ người bệnh.
- Dùng toàn bộ một bằng chứng thu gộp cho mỗi bảng kê con.
- Phân bổ vào dòng đã hủy.
- Sửa số tiền nguồn để làm số dư bằng không.
- Đổi người chịu phí để che khoản chưa nhận.
- Dùng một số âm không rõ ý nghĩa để bù một khoản dương khác.

FHIR R4 PaymentReconciliation đề cập việc liên kết khoản thanh toán với các khoản chi tiết, yêu cầu, hóa đơn hoặc điều chỉnh để đối chiếu. Bài chỉ sử dụng ý tưởng truy vết nguồn và phần được phân bổ, không trình bày cấu trúc tích hợp hay hướng dẫn triển khai giao thức. [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html).

### 3.3. Ba phép cân đối cần giữ riêng

**Cân đối chi phí:**

```text
T = tổng dòng phí có hiệu lực sau điều chỉnh
T = tổng trách nhiệm của tất cả bên chịu phí
```

**Cân đối theo từng bên p:**

```text
D_p = R_p - A_p

R_p: trách nhiệm đã duyệt của bên p trên phiên bản bảng kê.
A_p: tiền đủ điều kiện đã phân bổ vào các dòng phí hợp lệ cho bên p.
D_p: phần chưa được đối chiếu đủ của bên p.
```

Không cho phép coi A_p vượt R_p là một kết quả hoàn tất. Phần tiền vượt phải được phân loại riêng, không để lại như “số còn thiếu âm”. Không cộng D của các bên để che một bên thiếu và một bên thừa.

**Giải thích từng nguồn thu j trong tập bằng chứng đang xét:**

```text
I_j
= phân bổ đang có hiệu lực trên các bảng kê liên quan
+ khoản đã hoàn có bằng chứng độc lập, gắn về nguồn j
+ khoản còn chờ hoàn được theo dõi riêng
+ tiền nguồn j chưa phân bổ
```

Trong tình huống đơn giản của bài không có loại sử dụng nguồn nào khác. Bốn nhóm ở vế phải loại trừ nhau. Khi khoản chờ hoàn chuyển sang đã hoàn, chỉ chuyển nhóm, không trừ tiền lần thứ hai. Nếu tình huống thực hành khác có loại điều chỉnh bổ sung, phải định nghĩa lại mô hình trước khi tính; không tự nhét vào “chênh lệch”.

Các phép tính trên là quy ước đối chiếu dữ liệu hành chính, không phải hướng dẫn hạch toán hoặc chuẩn mực kế toán.

## 4. Cổng điều kiện đóng bảng kê

Mô hình dùng quyết định **đạt toàn bộ điều kiện**, không dùng điểm trung bình hay nút “bỏ qua”.

| Nhóm điều kiện | Câu hỏi phải trả lời “có” | Nếu chưa đạt |
|---|---|---|
| Đúng định danh | Bảng kê, hồ sơ, lượt khám và các dòng phí đã được liên kết đúng? | Chờ làm rõ liên kết hành chính |
| Đúng phiên bản | Phiên bản chi phí và phân chia trách nhiệm được duyệt còn là bản hiện hành? | Lấy lại dữ liệu và đối chiếu lại |
| Phạm vi hoàn chỉnh | Không còn yêu cầu hủy, thay đổi phí hoặc tranh chấp liên quan chưa xử lý? | Giữ bảng kê ở trạng thái chưa đủ điều kiện |
| Đủ bằng chứng | Mọi khoản dùng để phân bổ có kết luận xác minh độc lập phù hợp tại mốc xét? | Chờ kết luận hoặc loại khoản chưa đủ |
| Phân bổ đúng | Từng dòng, từng bên và từng nguồn đều truy vết được, không vượt hoặc trùng? | Sửa bằng bản ghi điều chỉnh được duyệt |
| Cân đối theo bên | D_p = 0 cho mọi bên trong phạm vi đóng? | Chỉ ghi nhận phần đã đủ, không đóng toàn bộ |
| Hết khoản treo liên quan | Không còn thu thừa chưa xử lý, hoàn chờ hoặc tiền chưa phân loại thuộc bảng kê? | Theo dõi khoản còn mở với người chịu trách nhiệm |
| Đúng quyền | Người kiểm tra và người chấp thuận đóng có quyền trên đúng phạm vi? | Chuyển đúng vai trò, không tự nâng quyền |
| Có thể truy vết | Lưu được ảnh chụp dữ liệu nghiệp vụ tại mốc đóng và lịch sử quyết định? | Chưa chốt, bổ sung hồ sơ hành chính cần thiết |

Các điều kiện về giá, giảm trừ, làm tròn, chuyển trách nhiệm và thẩm quyền là đầu vào đã duyệt trong bài. Không tự tạo một “dung sai nhỏ” hoặc “xóa nợ mặc định” để đạt cổng đóng.

### Luồng nghiệp vụ khái quát

```mermaid
flowchart TD
    A["Chọn bảng kê và phiên bản hành chính"] --> B["Kiểm tra liên kết hồ sơ, lượt khám và dòng phí"]
    B --> C{"Đúng phạm vi và bản hiện hành?"}
    C -- "Chưa" --> X["Hàng chờ làm rõ hành chính"]
    C -- "Đúng" --> D["Nhận kết luận bằng chứng từ vai trò độc lập"]
    D --> E["Đối chiếu nguồn tiền và phân bổ từng dòng, từng bên"]
    E --> F{"Còn thiếu, trùng, khoản treo hoặc tranh chấp?"}
    F -- "Có" --> X
    X --> Y["Giải quyết có lưu vết rồi kiểm tra lại"]
    Y --> B
    F -- "Không" --> G["Người có quyền xem xét bộ dữ liệu đóng"]
    G --> H{"Phiên bản vẫn hiện hành và đủ mọi điều kiện?"}
    H -- "Chưa" --> X
    H -- "Đủ" --> I["Ghi quyết định đóng bảng kê trong sổ giả lập"]
    I --> J["Giữ nguyên bản đã đóng và theo dõi điều chỉnh về sau"]
```

Sơ đồ chỉ mô tả công việc đối chiếu bảng kê. Không có nhánh điều khiển tiếp nhận, cấp cứu, chăm sóc hoặc xuất viện.

## 5. Sản phẩm mẫu: đóng bảng kê sau hủy một dịch vụ đã thu tiền

### 5.1. Dữ kiện và giả định

Đơn vị mô phỏng `CS-MO-PHONG` quản lý:

- Hồ sơ `NB-MP-012`, lịch hẹn `LH-MP-012`, lượt khám `LK-MP-012`.
- Bảng kê `BKE-012`; phiên bản V1 có bốn dòng dưới đây.
- Hai bên chịu phí: người bệnh, viết tắt **NB**, và tổ chức bảo hiểm giả lập, viết tắt **BH**.
- Mọi số tiền tính bằng VND, số nguyên, không có thuế, phí hay làm tròn bổ sung trong bài.
- Phân chia NB/BH đã được bộ phận có thẩm quyền trong tình huống duyệt. Đây không phải tỷ lệ bảo hiểm thực tế.
- Việc DV-D được phép hủy đã là đầu vào hành chính được duyệt; bài không đánh giá chỉ định chuyên môn.
- Không còn khoản tranh chấp hoặc điều chỉnh nào ngoài các dữ kiện được nêu.

| Dòng phí V1 | Tổng | NB chịu | BH chịu |
|---|---:|---:|---:|
| DV-A | 1.200.000 | 400.000 | 800.000 |
| DV-B | 800.000 | 200.000 | 600.000 |
| DV-C | 400.000 | 200.000 | 200.000 |
| DV-D | 600.000 | 600.000 | 0 |
| **Tổng V1** | **3.000.000** | **1.400.000** | **1.600.000** |

Ban đầu, kết luận độc lập cho `EVD-NB-01` xác nhận 1.400.000 VND đủ điều kiện đối chiếu cho khoản thu NB liên quan bảng kê.

Sau đó, yêu cầu hủy DV-D được duyệt. Bảng kê V2 giữ lịch sử V1, ghi giảm 600.000 VND ở DV-D và đưa DV-D ra khỏi tập dòng còn phải phân bổ.

| Dòng phí V2 | Tổng còn hiệu lực | NB chịu | BH chịu |
|---|---:|---:|---:|
| DV-A | 1.200.000 | 400.000 | 800.000 |
| DV-B | 800.000 | 200.000 | 600.000 |
| DV-C | 400.000 | 200.000 | 200.000 |
| DV-D, đã hủy | 0 | 0 | 0 |
| **Tổng V2** | **2.400.000** | **800.000** | **1.600.000** |

Không xóa dấu vết DV-D khỏi V1. Nếu 600.000 VND trước đó từng được phân bổ vào DV-D, phải có bản ghi đảo liên kết phân bổ đó. Khoản 600.000 VND được đưa vào nhóm chờ hoàn, không chuyển sang dòng khác để làm mất nghĩa vụ hoàn.

### 5.2. Các đầu vào thanh toán giả lập

| Tham chiếu | Kết luận độc lập được cung cấp | Phạm vi sử dụng |
|---|---|---|
| EVD-NB-01 | Thu 1.400.000, đủ điều kiện đối chiếu | 800.000 vào các dòng NB của BKE-012; 600.000 theo dõi hoàn |
| EVD-BH-01 | Thu gộp 1.000.000, đủ điều kiện đối chiếu | 600.000 thuộc BKE-012; 400.000 thuộc BKE-KHAC đã được xác nhận |
| EVD-BH-02 | Thu 1.000.000, đủ điều kiện đối chiếu | Toàn bộ thuộc BKE-012 |
| EVD-HOAN-01 | Hoàn 600.000, **ban đầu chưa có kết luận đủ điều kiện** | Liên quan khoản thu EVD-NB-01 và hủy DV-D |

Không được lấy cả 1.000.000 VND của EVD-BH-01 cộng vào BKE-012. Phần 400.000 VND thuộc BKE-KHAC được giữ ở phạm vi đó và không được tái sử dụng.

Các mã bằng chứng chỉ là tham chiếu tới đầu vào hộp kín. Bài không đưa cách thực hiện thu, hoàn hoặc xác minh giao dịch thật.

### 5.3. Kết quả phân bổ sau khi kiểm tra

| Dòng phí còn hiệu lực | Tiền NB từ EVD-NB-01 | Tiền BH từ EVD-BH-01 | Tiền BH từ EVD-BH-02 | Tổng đã phân bổ |
|---|---:|---:|---:|---:|
| DV-A | 400.000 | 600.000 | 200.000 | 1.200.000 |
| DV-B | 200.000 | 0 | 600.000 | 800.000 |
| DV-C | 200.000 | 0 | 200.000 | 400.000 |
| **Tổng** | **800.000** | **600.000** | **1.000.000** | **2.400.000** |

Kiểm tra theo bên:

```text
NB: R_NB = 800.000; A_NB = 800.000; D_NB = 0.
BH: R_BH = 1.600.000; A_BH = 600.000 + 1.000.000; D_BH = 0.
Tổng chi phí V2 = 2.400.000 = 800.000 + 1.600.000.
```

Dù hai số D đều bằng không, **chưa được đóng toàn bộ BKE-012** tại thời điểm hoàn tiền còn chờ. Phần tiền còn phải hoàn vẫn là một mục hành chính chưa kết thúc.

### 5.4. Khi nhận đủ đầu vào về hoàn tiền

Giả sử bộ phận xác minh độc lập sau đó cung cấp kết luận EVD-HOAN-01 đủ điều kiện đối chiếu, số tiền 600.000 VND, liên kết đúng với EVD-NB-01 và yêu cầu hủy DV-D đã duyệt.

Đối chiếu lại từng nguồn:

| Nguồn thu | Phân bổ đang có hiệu lực | Hoàn đã đủ bằng chứng | Chờ hoàn | Chưa phân bổ | Tổng giải thích nguồn |
|---|---:|---:|---:|---:|---:|
| EVD-NB-01: 1.400.000 | 800.000 cho BKE-012 | 600.000 | 0 | 0 | 1.400.000 |
| EVD-BH-01: 1.000.000 | 600.000 cho BKE-012 và 400.000 cho BKE-KHAC | 0 | 0 | 0 | 1.000.000 |
| EVD-BH-02: 1.000.000 | 1.000.000 cho BKE-012 | 0 | 0 | 0 | 1.000.000 |

Tiền thu gắn với riêng BKE-012 trước hoàn là:

```text
1.400.000 + 600.000 + 1.000.000 = 3.000.000.
Sau hoàn: 3.000.000 - 600.000 = 2.400.000.
```

Không nhầm số 3.400.000 VND của cả ba nguồn thu với tiền của riêng BKE-012. Trong tổng đó có 400.000 VND thuộc bảng kê khác.

Ở mốc này, nếu tất cả điều kiện tại mục 4 đều đạt và V2 vẫn hiện hành, người có quyền có thể ghi quyết định đóng **BKE-012/V2** trong mô hình sổ hành chính. Báo cáo thể hiện:

- Chi phí còn hiệu lực: 2.400.000 VND.
- Phần NB: 800.000 VND; đã phân bổ đủ 800.000 VND.
- Phần BH: 1.600.000 VND; đã phân bổ đủ 1.600.000 VND.
- Hoàn tiền liên quan: 600.000 VND, đã có kết luận độc lập phù hợp.
- Tiền chưa phân loại, hoàn chờ, thiếu theo từng bên: đều bằng không trong phạm vi này.
- Tham chiếu V1, hủy DV-D, đảo phân bổ nếu có và các bằng chứng vẫn truy vết được.

### 5.5. Các tiêu chí nghiệm thu từ tình huống

1. Nếu chỉ có EVD-NB-01 và thông tin BH sẽ trả 1.600.000 VND, chưa được đóng toàn bộ bảng kê.
2. Khi hủy DV-D, V1 vẫn đọc được theo quyền; V2 không còn phân bổ có hiệu lực vào DV-D.
3. Nếu EVD-BH-01 bị nhập lại dưới một bản hiển thị khác, số tiền đủ điều kiện không tăng thêm.
4. Khi hoàn 600.000 VND còn chờ, giao diện nêu đúng mục còn mở, không hiển thị “đã hoàn” hoặc “đã đóng”.
5. Khi có kết luận phù hợp cho hoàn tiền, khoản chờ hoàn chuyển từ 600.000 về 0; không bị ghi nhận hoàn hai lần.
6. Người kiểm tra xem được nguồn của 400.000 VND thuộc bảng kê khác trong phạm vi quyền, nhưng không được chuyển phần đó sang BKE-012.
7. Khi tất cả điều kiện đạt, bản ghi đóng chứa đúng V2 và dữ liệu đã xét; yêu cầu đóng lặp lại cùng phạm vi không tạo khoản thu hay phân bổ mới.
8. Mọi bước kiểm thử chỉ thay đổi trạng thái sổ hành chính, không thay đổi trạng thái chăm sóc hoặc xuất viện.

### 5.6. Phiếu kết luận đóng hoàn chỉnh trong mô hình

Đây là sản phẩm đầu ra ở mốc giả lập `K2`, sau khi đã nhận kết luận độc lập về hoàn tiền và kiểm tra lại toàn bộ cổng điều kiện. `K2` chỉ đánh dấu thứ tự diễn tiến, không phải thời điểm giao dịch thực. Các mã vai trò bên dưới cũng là mã học tập.

| Trường của phiếu | Nội dung đã chốt |
|---|---|
| Quyết định và phạm vi | QD-DONG-012; BKE-012/V2; CS-MO-PHONG; VND |
| Liên kết hành chính | NB-MP-012; LH-MP-012; LK-MP-012; DV-A, DV-B, DV-C có hiệu lực; DV-D đã hủy |
| Căn cứ trách nhiệm | Phân chia đã duyệt của V2: NB 800.000; BH 1.600.000; tổng 2.400.000 |
| Nguồn và phân bổ | EVD-NB-01: 800.000; EVD-BH-01: 600.000; EVD-BH-02: 1.000.000; chi tiết từng dòng theo mục 5.3 |
| Khoản hoàn và phạm vi ngoài | EVD-HOAN-01: 600.000 từ EVD-NB-01, đủ điều kiện tại K2; 400.000 của EVD-BH-01 vẫn thuộc BKE-KHAC |
| Kiểm tra cân đối | D_NB = D_BH = 0; hoàn chờ = 0; tiền chưa phân loại thuộc bảng kê = 0; không có phân bổ trùng/vượt |
| Kiểm tra và chấp thuận | KT-MP-012 kiểm tra; DUYET-MP-012 chấp thuận; hai vai trò có quyền trên BKE-012 tại K2, độc lập với nguồn kết luận xác minh |
| Kết luận, lịch sử | ĐÃ ĐÓNG BKE-012/V2 trong sổ hành chính; giữ V1, căn cứ hủy DV-D, bản ghi đảo nếu có và bộ tham chiếu bằng chứng đã xét |

Phiếu chỉ tham chiếu kết luận hộp kín theo quyền; không chứa thông tin thẻ, tài khoản, bí mật xác thực hoặc nội dung chuyên môn. Nếu chưa xem được phần nguồn dùng chung do thiếu quyền, chuyển kiểm tra tới vai trò được phép; không tự kết luận rằng phần đó còn trống.

### 5.7. Vì sao chọn thiết kế này?

| Điểm phân tích thiết kế | Lý do và điều kiện kiểm chứng |
|---|---|
| Đóng theo phiên bản và phạm vi | QD-DONG-012 gắn V2 thay vì chỉ gắn NB-MP-012, nên thay đổi định danh hoặc phí về sau không làm mất dữ kiện đã xét. Nếu V3 có hiệu lực trước khi chấp thuận, phải đánh giá lại, không dùng phiếu V2 để đóng V3. |
| Kiểm tra cả trách nhiệm đích lẫn nguồn | Bảng phân bổ theo dòng chứng minh đúng phần NB/BH; bảng giải thích nguồn giữ riêng 400.000 của BKE-KHAC. Hai phép kiểm tra ngăn đủ tổng nhưng sai bên hoặc dùng tiền của bảng kê khác. |
| Tách hoàn chờ khỏi hoàn đủ bằng chứng | Khoản 600.000 không biến mất khi DV-D bị hủy. Chỉ thay nhóm từ chờ hoàn sang đã hoàn khi nhận đầu vào phù hợp; do đó D_NB = D_BH = 0 vẫn chưa đủ ở nhánh hoàn chờ. |
| Tách quyền và giữ lịch sử | Người đề nghị không tự xác minh nguồn; người chấp thuận dùng bộ dữ liệu hiện hành theo quyền. Thông tin thay thế sau đóng dẫn tới hồ sơ điều chỉnh, không sửa phiếu cũ hoặc truy cập thêm nội dung chuyên môn. |

## 6. Các nhánh không được bỏ qua

### 6.1. Lịch hẹn trùng

Hai lịch hẹn `LH-MP-012-A` và `LH-MP-012-B` có thể là bản trùng của một yêu cầu đặt chỗ. Không tự sinh hai khoản phí hoặc hai bảng kê đã thu chỉ vì có hai lịch hẹn.

Đối với việc đóng bảng kê, cần biết dòng phí nào thực sự có căn cứ phát sinh đã được duyệt. Nếu có nghi vấn một dịch vụ bị đưa vào bảng kê hai lần do trùng lịch, giữ công việc chốt bảng kê trong hàng chờ làm rõ. Không kết luận về việc người bệnh có được sử dụng dịch vụ hay không.

### 6.2. Gộp hồ sơ trùng

Giả sử hồ sơ `NB-CU-012` được đề nghị gộp vào `NB-MP-012`. Cùng tên, cùng số tiền hoặc cùng người nộp không đủ làm căn cứ chuyển tiền.

Cần đầu vào gộp hồ sơ do người có quyền xem xét và duyệt, bảng liên kết định danh cũ/mới cùng dấu vết. Các mã bảng kê, lượt khám và bằng chứng lịch sử vẫn được giữ. Trước khi dùng nguồn tiền từng gắn với hồ sơ cũ, phải xem lại đúng liên kết nghiệp vụ.

Không nhân đôi bằng chứng, không tự bù số dư giữa hai hồ sơ, không xóa lịch sử sai liên kết. Chưa rõ quan hệ định danh thì chưa chốt bảng kê liên quan.

### 6.3. Điều chỉnh kết quả có lưu vết

Kết quả `KQ-MP-012/V2` thay thế V1 là thay đổi của đối tượng kết quả. Thu ngân không cần đọc nội dung chuyên môn để kết luận có tăng hay giảm phí.

- Nếu không có quyết định điều chỉnh phí có thẩm quyền, không tự tạo phí hoặc hoàn tiền từ việc đổi phiên bản kết quả.
- Nếu có quyết định điều chỉnh phí đã duyệt và có liên quan bảng kê, ghi nhận tham chiếu cần thiết, tạo phiên bản bảng kê điều chỉnh và đối chiếu lại.
- Giữ liên hệ kết quả cũ/mới để truy vết trong phạm vi được phép; không sao chép nội dung kết quả vào ghi chú thu tiền.
- Nếu bảng kê đã đóng, chuyển sang luồng điều chỉnh hành chính, không ghi đè ảnh chụp phiên bản đã đóng.

### 6.4. Thông tin thay đổi ngay trước khi đóng

Khi người kiểm tra đang xem V2 nhưng một thay đổi phí hợp lệ đã tạo V3, chấp thuận dựa trên V2 không đủ để đóng V3. Phải lấy lại phạm vi hiện hành và đánh giá lại.

Nếu hai người cùng đề nghị đóng một phiên bản, kết quả mong đợi chỉ là một quyết định đóng có hiệu lực cho phạm vi đó. Không phát sinh thêm tiền, hoàn tiền hoặc phân bổ chỉ vì thao tác được lặp lại. Đây là yêu cầu hành vi nghiệp vụ, không phải mô tả cơ chế kỹ thuật.

### 6.5. Bằng chứng bị thay thế sau đóng

Bản ghi đã đóng là lịch sử những gì đã được kết luận tại mốc đóng. Khi có thông tin độc lập mới cho thấy một bằng chứng cần xem lại:

1. Giữ bản ghi đóng cũ và bộ tham chiếu đã dùng.
2. Ghi hồ sơ điều chỉnh với lý do, nguồn thông tin mới và phạm vi ảnh hưởng.
3. Giao đúng vai trò kiểm tra lại số tiền, phân bổ, khoản thiếu hoặc hoàn.
4. Lập phiên bản kết quả đối chiếu mới, có phê duyệt phù hợp.

Không lặng lẽ sửa quá khứ, không mặc định người bệnh phải gánh phần thay đổi và không dùng tình trạng tài chính này để điều khiển các quyết định chuyên môn.

## 7. Trạng thái sổ hành chính và quyền thao tác

### 7.1. Các nhãn trạng thái dùng trong bài

| Nhãn | Ý nghĩa |
|---|---|
| NHÁP | Chưa hoàn thiện tập dòng phí và phân chia trách nhiệm |
| ĐANG ĐỐI CHIẾU | Đang xem xét đầu vào bằng chứng và phân bổ |
| CHƯA ĐỦ ĐIỀU KIỆN | Có ít nhất một mục hành chính còn mở, nêu rõ lý do |
| SẴN SÀNG XEM XÉT ĐÓNG | Bộ kiểm tra đã đạt; còn cần người có quyền xác nhận dữ liệu hiện hành |
| ĐÃ ĐÓNG | Đã ghi quyết định cho một phiên bản, phạm vi và mốc đối chiếu cụ thể |
| CẦN ĐIỀU CHỈNH | Có thông tin mới ảnh hưởng bản đã đóng, cần luồng điều chỉnh có lưu vết |

Đây là nhãn học tập tự định nghĩa, không được ánh xạ mặc định thành trạng thái Invoice, Account, giao dịch thanh toán hay lượt khám trong một tiêu chuẩn.

Một bảng kê “đã đóng” vẫn có thể được tham chiếu trong công việc điều chỉnh sau đó. Người xem phải phân biệt **bản đã đóng trước đây** với **tình trạng đối chiếu hiện tại**.

### 7.2. Phân tách vai trò trong tình huống giả lập

| Vai trò | Được làm trong phạm vi được giao | Không được làm |
|---|---|---|
| Nhân viên lập bảng kê | Tập hợp dòng phí và gửi yêu cầu kiểm tra | Tự đổi căn cứ phí hoặc kết luận xác minh tiền |
| Bộ phận xác minh độc lập | Cung cấp kết luận bằng chứng được ủy quyền | Tự phân bổ rồi tự chấp thuận đóng cùng hồ sơ |
| Nhân viên phân bổ | Đề xuất liên kết nguồn tiền với dòng và bên chịu phí | Vượt tiền nguồn, đổi người chịu phí tùy ý |
| Người kiểm tra | Đối chiếu bảng kê, nguồn tiền, khoản treo và phiên bản | Bỏ qua bất nhất để đạt tổng bằng nhau |
| Người chấp thuận đóng | Ghi quyết định khi đúng quyền và đủ điều kiện | Ghi đè bản đã đóng hoặc tự xác minh nguồn mình đề xuất |
| Người duyệt điều chỉnh | Xem xét lý do và kết quả điều chỉnh được giao | Xóa dấu vết bản cũ |
| Người kiểm tra lịch sử | Đọc bằng chứng và lịch sử theo nhu cầu được phép | Chỉnh sửa dữ liệu nghiệp vụ đang xem |

Phân tách trên là thiết kế của mô hình, không phải tuyên bố nghĩa vụ pháp lý áp dụng cho mọi cơ sở.

Nhân viên thu tiền chỉ cần dữ liệu định danh hành chính tối thiểu, dòng phí, phần trách nhiệm và tham chiếu bằng chứng. Không cấp toàn bộ nội dung hồ sơ chuyên môn chỉ để đối chiếu một khoản thu. Người nộp hộ không tự có quyền xem bảng kê hoặc dữ liệu người bệnh chỉ vì đã nộp tiền.

## 8. Bộ dữ liệu lưu cùng quyết định đóng

Một quyết định có thể truy vết cần tham chiếu:

- Mã bảng kê, phiên bản, phạm vi và đơn vị tiền tệ.
- Phiên bản dòng phí, phân chia trách nhiệm và các điều chỉnh đã dùng.
- Tập bằng chứng độc lập cùng phiên bản kết luận tại mốc xét.
- Phân bổ có hiệu lực, nguồn tiền dùng chung với bảng kê khác, khoản hoàn liên quan.
- Kết quả kiểm tra số dư từng bên và khoản treo.
- Người lập, kiểm tra, chấp thuận; mốc hành động và phạm vi quyền.
- Lý do từ chối hoặc chấp thuận đóng.
- Liên kết tới quyết định trước/sau nếu có điều chỉnh.

Không ghi bí mật thanh toán hay nội dung kết quả chuyên môn vào lịch sử đóng. Bảo vệ quyền xem và quyền sửa nhật ký riêng với quyền vận hành bảng kê.

HL7 FHIR R4 AuditEvent cung cấp ngữ cảnh về việc ghi nhận sự kiện phục vụ kiểm tra, bao gồm tác nhân và các đối tượng liên quan; tài liệu cũng lưu ý tính toàn vẹn và giới hạn truy cập của bản ghi kiểm tra. Bộ dữ liệu đóng ở trên là thiết kế nghiệp vụ minh họa, không phải cấu trúc bắt buộc của AuditEvent. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả hành chính | Cách sửa cụ thể |
|---|---|---|
| Đóng theo tổng: tổng thu bằng tổng phí nhưng NB thiếu, BH thừa | Bù chéo che trách nhiệm chưa được đối chiếu của một bên | Đối chiếu lại từng bên và từng dòng; chỉ xem xét đóng khi mọi D_p = 0 và các cổng khác đều đạt |
| Coi bảo lãnh là tiền: chỉ có xác nhận phần BH chịu | Nhầm quyết định trách nhiệm với đầu vào tiền nhận, khiến phần BH thiếu bị ghi đã thu | Giữ số phải đối chiếu của BH; chờ kết luận độc lập đủ điều kiện, không tăng A_BH từ bảo lãnh |
| Dùng ảnh chụp làm kết luận: nhân viên tự đánh dấu “đã xác minh” | Người muốn dùng khoản tiền đồng thời tự tạo căn cứ cho chính khoản đó | Ghi nhận yêu cầu đối chiếu và chờ đầu vào chỉ đọc của vai trò độc lập |
| Tính một nguồn hai lần: hai bản hiển thị cùng bằng chứng | Tiền có thể phân bổ bị phóng đại dù không có nguồn mới | Giữ một nguồn tham chiếu; rà lại mọi phân bổ liên quan trước khi xem xét đóng |
| Quên khoản hoàn: dòng đã hủy, D_p = 0 nhưng hoàn còn chờ | Nghĩa vụ hoàn 600.000 có thể bị che vì chỉ kiểm tra phần phí còn lại | Theo dõi riêng khoản hoàn; chưa đóng toàn bộ cho tới khi có kết luận phù hợp và không còn mục mở |
| Đếm hoàn hai lần: vừa giảm tiền nguồn vừa cộng số đã hoàn | Phương trình nguồn sai vì một khoản bị phản ánh ở hai nơi | Giữ nguyên giá trị nguồn ban đầu; chuyển số tiền giữa các nhóm loại trừ nhau, không trừ lần hai |
| Dồn thu gộp sai bảng kê: ghi trọn 1.000.000 vào nhiều bảng kê | Không kiểm tra toàn phạm vi nguồn dẫn tới tái sử dụng phần đã thuộc nơi khác | Đối chiếu toàn bộ nguồn: 600.000 cho BKE-012, 400.000 cho BKE-KHAC; không dùng 400.000 để bù thiếu |
| Dùng gộp hồ sơ để gộp tiền: chuyển tiền sang hồ sơ mới không căn cứ | Thay liên kết định danh bị hiểu thành quyền bù số dư, mất truy vết từng khoản | Kiểm tra phê duyệt gộp, liên kết mã cũ/mới và căn cứ từng khoản; chưa rõ thì giữ việc chốt ở hàng chờ |
| Tự tính lại phí theo kết quả: đổi kết quả kéo theo tăng phí | Phiên bản kết quả bị dùng thay quyết định điều chỉnh phí có thẩm quyền | Tách hai phiên bản; chỉ thay bảng kê khi nhận quyết định phí đã duyệt, không đọc nội dung chuyên môn để tự tính |
| Đóng trên bản cũ: ghi V2 trong khi V3 đã có hiệu lực | Quyết định không còn phản ánh phạm vi phí đang được yêu cầu đối chiếu | Lấy lại bản hiện hành và kiểm tra lại trách nhiệm, phân bổ, khoản hoàn cùng các điều kiện đóng |
| Sửa trực tiếp bản đã đóng: báo cáo mới khác báo cáo trước mà không có liên kết | Mất dấu vết căn cứ và người chịu trách nhiệm của quyết định cũ | Tạo hồ sơ điều chỉnh có lý do, nguồn mới và người duyệt; giữ nguyên bộ dữ liệu đã đóng |
| Dùng trạng thái thu cho chuyên môn: nối thiếu tiền với chăm sóc hoặc xuất viện | Vượt phạm vi bài, trộn đối chiếu sổ hành chính với quyết định chăm sóc | Loại liên kết đó khỏi yêu cầu; kiểm thử rằng mọi nhãn đối chiếu chỉ tác động sổ hành chính, không làm điều kiện tiếp nhận/cấp cứu/chăm sóc/nhập viện/xuất viện |

## Bài thực hành

Mỗi bài dưới đây là một tình huống riêng, không cộng dồn với BKE-012 hoặc với bài khác. Mọi bằng chứng là đầu vào giả lập hộp kín; không yêu cầu thực hiện thu, hoàn hay xác thực thanh toán.

### Bài 1. Đối chiếu cơ bản và lập quyết định

Bảng kê `BT-00/V1` có một dòng phí 600.000 VND: NB chịu 240.000, BH chịu 360.000 theo phân chia đã duyệt. Hai nguồn `EVD-00-NB` và `EVD-00-BH` tương ứng 240.000 và 360.000 đã có kết luận độc lập đủ điều kiện, được phân bổ đúng toàn bộ vào phần của từng bên. V1 là bản hiện hành; không có tranh chấp, thu thừa, hoàn chờ, tiền chưa phân loại hoặc thay đổi đang chờ. Các vai trò kiểm tra và chấp thuận đều có quyền, độc lập với nguồn kết luận xác minh.

Yêu cầu:

1. Lập bảng R_p, A_p, D_p cho NB và BH; giải thích mỗi nguồn bằng phương trình bốn nhóm.
2. Viết phiếu kết luận hành chính ngắn gồm phạm vi, căn cứ trách nhiệm, nguồn và phân bổ, khoản còn mở, vai trò và kết luận.
3. Nêu giới hạn tác động của quyết định này.

### Bài 2. Đủ phần phải chịu nhưng còn hoàn chờ

Bảng kê `BT-01` có tổng chi phí còn hiệu lực 960.000 VND: NB chịu 360.000, BH chịu 600.000. Bằng chứng thu NB 400.000 đã được xác minh độc lập; 360.000 được phân bổ đúng, 40.000 thuộc yêu cầu hoàn đã duyệt nhưng còn chờ kết luận xác minh hoàn. BH có bằng chứng 600.000 và đã phân bổ đủ. Không có khoản khác.

Yêu cầu:

1. Tính D_NB và D_BH.
2. Lập phương trình giải thích nguồn NB.
3. Quyết định có thể đóng toàn bộ hay không, nêu chính xác mục còn mở.
4. Nêu đầu vào cần nhận trước khi xem xét đóng lại.

### Bài 3. Thu gộp và thông tin chi trả dự kiến

Bảng kê `BT-02` cần đối chiếu 600.000 VND phần BH. Có một bằng chứng thu gộp 750.000 VND đã được xác minh, trong đó 450.000 thuộc BT-02 và 300.000 thuộc bảng kê khác. Ngoài ra có thông báo BH dự kiến trả thêm 150.000 cho BT-02, chưa có kết luận tiền nhận đủ điều kiện. Không có nghĩa vụ NB hoặc điều chỉnh khác.

Yêu cầu:

1. Xác định A_BH và D_BH.
2. Giải thích tại sao không được dùng 750.000 cho BT-02.
3. Nêu nhãn hành chính phù hợp và bằng chứng còn cần.
4. Chỉ ra vì sao 300.000 của bảng kê khác không giải quyết phần thiếu.

### Bài 4. Thiết kế xử lý thay đổi phiên bản khi đang xem xét

Bảng kê `BT-03/V1` có 500.000 VND, NB chịu toàn bộ, đã có bằng chứng độc lập và phân bổ đủ. Trong lúc người kiểm tra xem V1, một yêu cầu hủy đã duyệt tạo V2 còn 420.000 VND. Phần 80.000 thừa đã được chuyển sang mục chờ hoàn, chưa có kết luận hoàn đủ điều kiện.

Yêu cầu:

1. Người chấp thuận có thể đóng theo V1 đang mở trên màn hình không?
2. Mô tả cách giữ quan hệ V1, V2, đảo phân bổ và khoản chờ hoàn.
3. Nêu điều kiện xem xét đóng V2.
4. Xác nhận những trạng thái nào ngoài sổ hành chính không bị thay đổi bởi kết quả này.
5. Viết hai tiêu chí nghiệm thu dạng Cho trước – Khi – Thì: một tiêu chí cho yêu cầu đóng trên bản cũ và một cho V2 khi hoàn còn chờ. Mỗi tiêu chí nêu trạng thái sổ mong đợi và dữ liệu lịch sử phải giữ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** NB: R = A = 240.000, D = 0; BH: R = A = 360.000, D = 0. Nguồn NB: 240.000 = 240.000 phân bổ + 0 đã hoàn + 0 chờ hoàn + 0 chưa phân bổ. Nguồn BH: 360.000 = 360.000 + 0 + 0 + 0. Phiếu tham chiếu BT-00/V1, phân chia đã duyệt 600.000 = 240.000 + 360.000, EVD-00-NB/BH và phân bổ đúng bên; ghi khoản còn mở bằng 0, vai trò kiểm tra/chấp thuận có quyền và mốc dữ liệu đã xét. Kết luận có thể ĐÃ ĐÓNG trong sổ giả lập vì toàn bộ điều kiện đã được cung cấp là đạt. Quyết định chỉ chốt phiên bản hành chính này; không xác nhận giao dịch thật, không kết thúc hồ sơ hay điều khiển tiếp nhận, cấp cứu, chăm sóc, nhập viện hoặc xuất viện.
2. **Bài 2:** D_NB = 0 và D_BH = 0. Nguồn NB: 400.000 = 360.000 phân bổ + 0 đã hoàn + 40.000 chờ hoàn + 0 chưa phân bổ. Chưa đóng toàn bộ vì khoản hoàn 40.000 còn mở. Cần kết luận độc lập phù hợp cho khoản hoàn, sau đó chuyển đúng nhóm và kiểm tra lại toàn bộ điều kiện; số dư theo bên bằng 0 không thay thế kiểm tra hoàn chờ.
3. **Bài 3:** A_BH = 450.000; D_BH = 600.000 - 450.000 = 150.000. Nguồn 750.000 đã có 300.000 thuộc bảng kê khác, không phải tiền còn trống để bù. Thông báo dự kiến không tạo thêm tiền đủ điều kiện. Giữ BT-02 ở nhãn CHƯA ĐỦ ĐIỀU KIỆN, nêu thiếu bằng chứng cho 150.000 phần BH; chỉ tính tăng A_BH khi nhận đầu vào độc lập phù hợp và phân bổ đúng.
4. **Bài 4:** Không đóng theo V1 đã lỗi thời. Giữ V1 trong lịch sử, dùng V2 hiện hành, ghi đảo phần phân bổ 80.000 không còn phù hợp và theo dõi hoàn 80.000; nguồn 500.000 = 420.000 phân bổ + 0 đã hoàn + 80.000 chờ hoàn + 0 chưa phân bổ. Chỉ xem xét đóng V2 sau khi khoản hoàn có kết luận phù hợp, chuyển nhóm không đếm hai lần và các điều kiện khác đều đạt. Không thay đổi trạng thái tiếp nhận, cấp cứu, chăm sóc, chuyên môn, nhập viện hoặc xuất viện.
   - **Tiêu chí bản cũ:** Cho trước V1 đang được xem và V2 đã hiện hành; khi gửi yêu cầu đóng V1; thì không tạo quyết định đóng dựa trên bản cũ, yêu cầu đối chiếu lại V2 và giữ liên kết V1 → V2 cùng căn cứ hủy.
   - **Tiêu chí hoàn chờ:** Cho trước V2 còn 420.000 và hoàn 80.000 chưa đủ bằng chứng; khi xem xét đóng V2; thì giữ CHƯA ĐỦ ĐIỀU KIỆN, nêu đúng lý do hoàn chờ và giữ nguồn 500.000, bản ghi đảo cùng lịch sử V1. Cả hai tiêu chí ngăn chốt sai phạm vi mà không can thiệp công việc ngoài sổ hành chính.

</details>

## Câu hỏi tự kiểm tra

1. Phân chia trách nhiệm khác phân bổ tiền ở điểm nào, và người nộp hộ có tự trở thành bên chịu phí không?
2. Vì sao kết luận “BH chấp thuận phần chịu phí” và ảnh chụp do người nộp gửi đều không tự đủ để đóng bảng kê?
3. Nếu D_p = 0 cho mọi bên nhưng một nguồn còn tiền chưa phân loại thuộc bảng kê thì có được bỏ qua phần đó không? Vì sao?
4. Hai người gửi lại yêu cầu đóng cùng một phiên bản có làm phát sinh thêm nguồn tiền hoặc quyết định đóng có hiệu lực thứ hai không?
5. Bằng chứng bị thay thế sau đóng khác thay đổi phiên bản ngay trước đóng ở cách giữ lịch sử và xử lý thế nào?
6. Người nộp hộ hoặc nhân viên đối chiếu có cần được xem nội dung kết quả chuyên môn để làm xong việc đóng bảng kê không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Phân chia trách nhiệm xác định mỗi bên phải chịu bao nhiêu theo căn cứ đã duyệt; phân bổ chỉ ra nguồn đủ điều kiện nào đáp ứng phần nào của nghĩa vụ đó. Người nộp hộ không tự thành bên chịu phí vì quan hệ nộp thay không thay đổi quyết định trách nhiệm.
2. **Câu 2:** Chấp thuận của BH là đầu vào về trách nhiệm, còn ảnh chụp chỉ là thông tin để yêu cầu đối chiếu. Mô hình đòi hỏi kết luận độc lập về bằng chứng đúng phạm vi và phân bổ hợp lệ; không cho người đề nghị tự tạo kết luận xác minh.
3. **Câu 3:** Không. D_p chỉ đo phần trách nhiệm chưa được phân bổ; không giải thích số tiền thừa hoặc chưa phân loại. Khoản thuộc phạm vi phải được làm rõ có lưu vết, không tự xóa, tự đổi người chịu hoặc giấu bằng bù chéo.
4. **Câu 4:** Không. Lặp yêu cầu không sinh thêm sự kiện tiền hay phân bổ; phạm vi và phiên bản đó chỉ có một quyết định đóng có hiệu lực. Vẫn cần nhận diện yêu cầu, kiểm tra quyền và ghi dấu vết phù hợp để giải thích các lần gửi.
5. **Câu 5:** Trước đóng phải lấy lại phiên bản hiện hành rồi đánh giá lại, không chốt theo màn hình cũ. Sau đóng giữ nguyên bộ dữ liệu và kết luận lịch sử, mở hồ sơ điều chỉnh từ thông tin mới; nếu cần có phiên bản đối chiếu mới được duyệt, không viết lại quá khứ.
6. **Câu 6:** Không. Chỉ cấp dữ liệu định danh hành chính tối thiểu, dòng phí, trách nhiệm và tham chiếu bằng chứng cần thiết theo quyền. Nộp tiền không tự cấp quyền xem bảng kê hoặc hồ sơ; đổi kết quả cũng không tự tạo thay đổi phí nên không cần sao chép nội dung chuyên môn vào sổ.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ bảng kê, phiên bản, đơn vị tiền tệ, mốc dữ liệu và phạm vi các bên được xét.
- [ ] Tách đúng hồ sơ, lịch hẹn, lượt khám, chỉ định, kết quả và dòng phí; không tự sinh phí từ lịch hẹn trùng.
- [ ] Kiểm tra bản chi phí và phân chia trách nhiệm hiện hành; không chấp thuận dựa trên phiên bản đã lỗi thời.
- [ ] Chỉ dùng kết luận xác minh độc lập phù hợp; không coi bảo lãnh, thông báo dự kiến hoặc ảnh chụp là tiền đủ điều kiện.
- [ ] Đối chiếu từng dòng và từng bên, bảo đảm không có phân bổ vượt trách nhiệm hoặc bù chéo để che thiếu.
- [ ] Giải thích từng nguồn bằng các nhóm loại trừ nhau; cộng cả phần thuộc bảng kê khác và loại bản hiển thị trùng.
- [ ] Với dòng hủy đã thu tiền, giữ lịch sử dòng, bản ghi đảo nếu có và liên kết khoản hoàn; không đóng khi hoàn còn chờ.
- [ ] Kiểm tra không còn tiền chưa phân loại, thu thừa chưa xử lý hoặc tranh chấp thuộc phạm vi đóng.
- [ ] Xác nhận đúng quyền và phân tách vai trò; không tự xác minh nguồn mình đề nghị dùng, không mở thêm nội dung chuyên môn.
- [ ] Kiểm thử yêu cầu đóng lặp và thay đổi phiên bản ngay trước chấp thuận: không sinh thêm tiền hoặc chốt nhầm bản.
- [ ] Giữ bộ dữ liệu của quyết định cũ khi có thông tin sau đóng; liên kết hồ sơ điều chỉnh và dấu vết gộp định danh được duyệt.
- [ ] Xác nhận mọi trạng thái/chờ/đóng chỉ thuộc sổ hành chính giả lập, không làm điều kiện tiếp nhận, cấp cứu, chăm sóc, nhập viện hoặc xuất viện; không có hướng dẫn giao dịch thật.

## 9. Tóm tắt để áp dụng khi phân tích yêu cầu

Trước khi viết quy tắc “đóng bảng kê”, hãy hỏi rõ **đóng phiên bản nào, gồm phần của những ai và còn khoản hành chính nào chưa giải thích được**.

Một mô hình nhất quán cần đồng thời giữ được:

- Dòng phí và trách nhiệm hiện hành được duyệt.
- Bằng chứng độc lập, không bị tạo ra bởi thao tác đóng.
- Phân bổ đúng nguồn, đúng dòng, đúng bên, không trùng hoặc vượt.
- Không còn thiếu, thu thừa chưa xử lý, hoàn chờ hay tranh chấp thuộc phạm vi đóng.
- Quyết định có quyền, có mốc dữ liệu và có lịch sử điều chỉnh.

Đủ tiền theo tổng chỉ là một phép kiểm tra. Đủ bằng chứng, đúng phân bổ và hết mục còn mở trong phạm vi mới tạo được cơ sở đóng sổ hành chính giả lập.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu để tham khảo khái niệm. Dùng cố định **FHIR R4 v4.0.1** cho nhất quán; không tuyên bố đây là phiên bản mới nhất. Không nguồn nào được dùng để khẳng định một tiêu chuẩn pháp lý, tỷ lệ bảo hiểm hoặc chính sách thanh toán áp dụng tại Việt Nam.

1. [HL7 FHIR R4: Invoice](https://hl7.org/fhir/R4/invoice.html): phạm vi tài liệu tính phí, dòng phí và tổng giá.
2. [HL7 FHIR R4: PaymentNotice](https://hl7.org/fhir/R4/paymentnotice.html): phân biệt thông báo thanh toán với phản hồi chi trả và đối chiếu.
3. [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): liên kết khoản tiền và các phần được phân bổ.
4. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): ngữ cảnh ghi sự kiện, tính toàn vẹn và giới hạn truy cập nhật ký.

Điều kiện đóng, nhãn trạng thái, vai trò, số liệu và bài tập là mô hình học tập của bài. Khi đặc tả một hệ thống thật, các đầu vào chính sách phải do người có thẩm quyền cung cấp; không chuyển nguyên ví dụ này thành quy trình giao dịch thực.
