# Nhận phản hồi chấp nhận, chấp nhận một phần và từ chối theo dòng phí

> **Trọng tâm:** Một dấu nhận gói không chứng minh nội dung đã được chấp nhận. Phản hồi được xác nhận cũng chưa tự trở thành bằng chứng đối soát đầy đủ. Cần ghép đúng từng dòng của đúng phiên bản, giữ rõ phần đã có kết luận và phần còn thiếu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt dấu nhận mờ nội dung, phản hồi được xác nhận và bằng chứng đối soát.
2. Đọc một phản hồi theo từng dòng, không suy trạng thái cả gói từ một dòng.
3. Phân biệt chấp nhận toàn bộ, chấp nhận một phần, từ chối và chưa đủ phản hồi.
4. Phát hiện phản hồi lặp, sai phiên bản hoặc chưa nói rõ phần còn lại.
5. Lập bảng đối chiếu điểm có thể truy ngược về nguồn lớp học mà không gán nghĩa vụ cho bất kỳ người bệnh hay bên chi trả thật nào.

## 1. Phạm vi bài học

Bài học thuộc chương **Đối soát bảo hiểm** của BUSINESS_DOMAIN_HEALTHCARE. Ta phân tích việc tiếp nhận phản hồi trong vận hành hành chính cơ sở y tế, không học lại công cụ BA cơ bản đã có trong BUSINESS_ANALYSIS.

**Toàn bộ gói, dòng, nhãn vai trò và điểm trong bài đều do giảng viên dựng cho lớp học.** Điểm không đổi ra tiền, không biểu thị giá, mức hưởng hay khoản ai phải trả. “Dòng phí” là tên chủ đề; các dòng thực hành chỉ là thẻ điểm phi tài chính. Không đưa dữ liệu thật, hồ sơ gửi thật, cấu trúc trao đổi thật hay nội dung lâm sàng vào bài.

Các quy ước dưới đây không dùng để nộp hồ sơ bảo hiểm, quyết định điều kiện hưởng, xác định nghĩa vụ người bệnh, thu tiền, hoàn tiền hoặc thực hiện thanh toán. Không có hướng dẫn pháp lý, tài chính, chẩn đoán hay điều trị. Nội dung chuyên môn của chỉ định và kết quả được coi như hộp kín, chỉ quan sát mã tham chiếu giả lập và phiên bản.

## 2. Trước hết phải phân biệt đúng các đối tượng

Trong bối cảnh quản lý y tế, một dòng được đưa ra đối chiếu có thể liên hệ với nhiều đối tượng. Không dùng một nhãn thay cho tất cả:

| Đối tượng | Vai trò trong tình huống mô phỏng | Không được tự suy |
|---|---|---|
| Hồ sơ người bệnh giả lập | Giữ định danh mô phỏng và lịch sử thay đổi liên kết | Hai hồ sơ gần giống chắc chắn là cùng một người |
| Lịch hẹn | Ghi một dự định sử dụng nguồn lực theo lịch | Có lịch hẹn nghĩa là đã có lượt khám hoặc dịch vụ hoàn tất |
| Lượt khám | Là ngữ cảnh tiếp nhận vận hành trong bài tập | Mọi dòng cùng hồ sơ đều thuộc cùng lượt |
| Chỉ định giả lập | Là đối tượng được dòng thực hành tham chiếu | Có chỉ định đồng nghĩa có kết quả hoặc có phần được chấp nhận |
| Kết quả giả lập | Có định danh và phiên bản riêng; nội dung được che kín | Sửa kết quả tự động làm phản hồi cũ còn hiệu lực hoặc mất hiệu lực |
| Dòng thực hành | Là đơn vị điểm đang được phản hồi | Trạng thái của dòng này quyết định trạng thái dòng khác |
| Gói lớp học | Gom một tập dòng tại một phiên bản xác định | Dấu nhận gói là kết luận cho từng dòng |

Ví dụ, hai lịch hẹn mô phỏng trùng nhau chưa đủ để tự gộp hai dòng. Việc gộp hồ sơ trùng, nếu được đưa vào bài tập, phải có phê duyệt thủ công giả lập và lưu lại liên kết trước/sau. Các thay đổi này không được dùng để xóa dấu vết phản hồi cũ.

## 3. Ba lớp bằng chứng khác nhau

### 3.1. Dấu nhận mờ nội dung

Đây là một thông báo hộp kín: lớp học chỉ biết một gói đã được ghi nhận là tới nơi. Người học không đọc hay suy diễn cấu trúc của thông báo đó.

Dấu nhận chỉ trả lời: **“Có dấu vết tiếp nhận gói nào đó theo tình huống đã cho hay chưa?”**

Nó không trả lời:

- Dòng nào đã có kết luận.
- Bao nhiêu điểm được chấp nhận.
- Phần còn lại bị từ chối hay chưa được xem xét.
- Gói có khớp đúng phiên bản đang đối chiếu hay không.
- Có thể đóng việc đối soát hay chưa.

Không ghi “đã chấp nhận” chỉ vì đã có dấu nhận.

### 3.2. Phản hồi được xác nhận

Trong bài, giảng viên cung cấp một tờ phản hồi và xác nhận nguồn của nó. Tờ này nêu kết luận cho một hay nhiều dòng thuộc một phiên bản gói xác định. Đây là **quy ước nội bộ của lớp**, không phải mô tả thủ tục xác thực của hệ thống bảo hiểm thật.

Phải kiểm tra riêng:

- Tờ phản hồi đang nói về gói, phiên bản và tập dòng nào.
- Dòng được nhắc tới có tồn tại trong bản bài tập tương ứng không.
- Mỗi kết luận có đủ điểm và lời giải thích cần thiết trong dữ kiện không.
- Đây là phản hồi bổ sung, bản thay thế có xác nhận hay bản lặp.
- Có dòng nào chưa được nhắc tới.

“Được xác nhận” nói về nguồn và phạm vi phản hồi. Nó **không bảo đảm phản hồi đã phủ hết các dòng**. Một tờ xác nhận ba trong bốn dòng vẫn là phản hồi thiếu một dòng.

### 3.3. Bằng chứng đối soát

Bằng chứng đối soát là tập đối chiếu do lớp học lập sau khi đã nối được:

- Bản gói lớp học cần kiểm tra.
- Tờ phản hồi được xác nhận, cùng giới hạn phạm vi.
- Các dòng và phiên bản khớp nhau.
- Phép kiểm tra điểm.
- Phần còn thiếu, sai lệch hoặc bị treo.
- Lịch sử thay thế và người kiểm tra mô phỏng.

Nó giúp một người học khác kiểm tra lại cùng kết luận. Không tạo bằng chứng bằng cách sao chép nhãn “thành công” từ màn hình hoặc che đi dòng chưa có phản hồi.

| Câu hỏi | Dấu nhận mờ nội dung | Phản hồi được xác nhận | Bằng chứng đối soát |
|---|---|---|---|
| Có dấu vết gói đã tới? | Có thể có | Có thể tham chiếu | Ghi nguồn liên quan |
| Có kết luận rõ cho từng dòng? | Không | Chỉ các dòng được nêu | Thể hiện dòng đã rõ và dòng còn thiếu |
| Có chứng minh khớp phiên bản? | Không tự chứng minh | Cần đọc phạm vi được xác nhận | Phải chỉ ra kết quả kiểm tra |
| Có phải xác nhận thanh toán? | Không | Không | Không |

## 4. Đọc trạng thái theo dòng, không theo cảm giác về cả gói

Trong mô hình lớp học, mỗi dòng có một số điểm đề xuất. Phần điểm của một dòng được chia thành ba vùng, không chồng lấn:

- **Chấp nhận:** phản hồi xác nhận rõ phần được chấp nhận.
- **Từ chối:** phản hồi xác nhận rõ phần không được chấp nhận.
- **Chưa rõ:** chưa có kết luận đủ dữ kiện cho phần này.

Quy ước bảo toàn điểm trong lớp:

**Điểm đề xuất = điểm chấp nhận + điểm từ chối + điểm chưa rõ.**

Đây chỉ là phép kiểm tra dữ kiện bài tập, không phải công thức tính mức hưởng hay nghĩa vụ tài chính. Nếu tổng không khớp, giữ ngoại lệ và kiểm tra nguồn; không tự sửa số để ép khớp.

| Tình huống của dòng | Cách ghi nhận trong lớp | Giới hạn kết luận |
|---|---|---|
| Toàn bộ điểm được chấp nhận rõ ràng | Chấp nhận toàn bộ | Chưa nói gì về hành động hoặc trách nhiệm tài chính |
| Có phần chấp nhận và phần từ chối đã rõ | Chấp nhận một phần, phần còn lại đã rõ | Giữ riêng hai phần và nguồn kết luận |
| Có phần chấp nhận nhưng chưa giải thích hết phần còn lại | Chấp nhận một phần, còn phần chưa rõ | Chưa đóng đối soát dòng |
| Toàn bộ điểm bị từ chối rõ ràng | Từ chối toàn bộ | Không chuyển số điểm đó sang một người hay bên khác |
| Dòng không có trong phản hồi | Chưa có phản hồi | Không gọi là từ chối |
| Có chữ kết luận nhưng thiếu số hoặc không khớp phiên bản | Chưa đủ bằng chứng đối soát | Không dùng nhãn chữ để thay phần còn thiếu |

Ví dụ: dòng đề xuất 10 điểm, phản hồi chấp nhận 6 điểm nhưng không nói gì về 4 điểm còn lại. Kết luận đúng là **6 điểm chấp nhận, 4 điểm chưa rõ**. Không được tự ghi 4 điểm từ chối.

Ngược lại, nếu phản hồi xác nhận chấp nhận 6 và từ chối 4, dòng đã có kết luận đủ 10 điểm. Dòng vẫn chỉ được chấp nhận một phần, dù việc đối chiếu của riêng dòng đã hết phần chưa rõ.

Hai chiều phải được giữ tách biệt:

- **Kết quả nội dung:** chấp nhận toàn bộ, chấp nhận một phần hoặc từ chối.
- **Mức đầy đủ của bằng chứng:** đủ, còn thiếu hoặc đang vướng sai lệch.

## 5. Luồng tiếp nhận và đối chiếu trong lớp

```mermaid
flowchart TD
    A[Gói lớp học đã chốt phiên bản] --> B[Có dấu nhận mờ nội dung]
    B --> C[Chờ tờ phản hồi được giảng viên xác nhận]
    C --> D{Đúng gói, phiên bản và dòng?}
    D -- Không --> E[Giữ ngoại lệ, không cộng vào bảng đang dùng]
    D -- Có --> F[Phân tách điểm chấp nhận, từ chối, chưa rõ]
    F --> G{Tổng điểm và phạm vi có khớp?}
    G -- Không --> E
    G -- Có --> H[Lập bằng chứng đối chiếu theo dòng]
    H --> I{Còn dòng hoặc phần điểm chưa rõ?}
    I -- Có --> J[Giữ đối soát mở, nêu phần thiếu]
    I -- Không --> K[Đủ bằng chứng đối chiếu trong phạm vi bài]
```

### Bước 1: Giữ nguyên bản gói cần đối chiếu

Xác định bản bài tập đang dùng trước khi đọc kết luận. Một phản hồi đúng cho bản cũ không được ngầm gắn vào bản mới.

Các nhãn như “Gói Sao”, “bản 1”, “dòng A” trong bài chỉ là thẻ trên giấy học tập, không phải tên trường dữ liệu hay mẫu tích hợp.

### Bước 2: Phân loại thứ vừa nhận

Người học phải nói rõ đang có dấu nhận, tờ phản hồi được xác nhận hay bản sao chưa xác định quan hệ. Không đưa cả ba vào một ô “đã xử lý”.

### Bước 3: Nối từng dòng và kiểm tra phạm vi

Không nối chỉ dựa vào tên hiển thị hoặc tổng điểm bằng nhau. Dùng đúng liên kết giả lập mà giảng viên đã cung cấp.

Dòng có tham chiếu sai hoặc không tìm thấy phải được để riêng. Không thêm dòng mới chỉ để hấp thụ phần điểm chênh.

### Bước 4: Tách kết luận và phần còn thiếu

Đối với từng dòng, chép đúng nội dung kết luận đã được xác nhận. Phần chưa được giải thích giữ là chưa rõ. Nếu lời kết luận mâu thuẫn với số, ghi nguyên mâu thuẫn để kiểm tra, không tự chọn bên thuận tiện hơn.

### Bước 5: Kiểm tra lặp và thay thế

Một bản sao của cùng phản hồi không tăng thêm điểm chấp nhận. Nếu có bản thay thế, chỉ dùng bản mới sau khi quan hệ thay thế đã được xác nhận trong tình huống; giữ bản cũ làm lịch sử.

Hai tờ khác nhau mà chưa rõ là bổ sung hay thay thế là một ngoại lệ, không phải hai phần để cộng mặc định.

### Bước 6: Tổng hợp đúng phạm vi

Tổng điểm toàn gói chỉ được diễn giải cùng số dòng đã có kết luận và số dòng còn thiếu. Tổng khớp không đủ chứng minh đúng nếu đã ghép nhầm hai dòng có cùng điểm.

Không chuyển từ “đủ bằng chứng đối chiếu trong lớp” sang “được thanh toán”, “đủ quyền lợi” hoặc “người bệnh phải trả”.

## 6. Sản phẩm mẫu — Tình huống xuyên suốt: Gói Sao

### 6.1. Dữ kiện ban đầu

Giảng viên cung cấp **Gói Sao, bản 1**, có bốn dòng độc lập:

| Dòng | Điểm đề xuất | Liên kết vận hành giả lập |
|---|---:|---|
| A | 40 | Lượt mô phỏng V-A, chỉ định giả lập C-A |
| B | 50 | Lượt mô phỏng V-A, chỉ định giả lập C-B |
| C | 30 | Lượt mô phỏng V-C, chỉ định giả lập C-C |
| D | 20 | Lượt mô phỏng V-D, chỉ định giả lập C-D |
| **Tổng** | **140** | Chỉ là tổng điểm lớp học |

Các nhãn không chứa tên, thông tin liên hệ, số hồ sơ thật hoặc chi tiết lâm sàng. Nội dung các chỉ định được che kín. Gói không thể dùng bên ngoài lớp.

Ở mốc đầu, lớp chỉ nhận một dấu nhận mờ nội dung. Kết luận duy nhất là đã có dấu vết tiếp nhận theo dữ kiện. Cả bốn dòng chưa có kết luận nội dung.

### 6.2. Tờ phản hồi thứ nhất

Giảng viên xác nhận tờ phản hồi thứ nhất thuộc Gói Sao, bản 1:

- A: chấp nhận 40 điểm.
- B: chấp nhận 30, từ chối 20 điểm.
- C: từ chối 30 điểm.
- Không nhắc tới D.

Bảng bằng chứng phải là:

| Dòng | Đề xuất | Chấp nhận | Từ chối | Chưa rõ | Cách đọc |
|---|---:|---:|---:|---:|---|
| A | 40 | 40 | 0 | 0 | Chấp nhận toàn bộ; đủ kết luận dòng |
| B | 50 | 30 | 20 | 0 | Chấp nhận một phần; đủ kết luận dòng |
| C | 30 | 0 | 30 | 0 | Từ chối toàn bộ; đủ kết luận dòng |
| D | 20 | 0 | 0 | 20 | Chưa có phản hồi |
| **Tổng** | **140** | **70** | **50** | **20** | **Còn mở vì dòng D** |

Kiểm tra: 70 + 50 + 20 = 140.

Không được báo “gói bị từ chối 70 điểm” bằng cách cộng phần từ chối 50 với phần chưa rõ 20. Cũng không gọi cả gói “chấp nhận một phần” rồi bỏ bảng dòng, vì nhãn tổng quát đó che khuất D chưa được phản hồi.

Cách báo ngắn đúng phạm vi: **“Bản 1 đã đối chiếu được kết luận cho A, B, C. D còn thiếu 20 điểm kết luận. Tổng hiện tại: chấp nhận 70, từ chối 50, chưa rõ 20 điểm.”**

### 6.3. Tờ phản hồi bổ sung

Giảng viên xác nhận tờ thứ hai **chỉ bổ sung cho D của bản 1**, không thay thế A, B, C:

- D: chấp nhận 8, từ chối 12 điểm.

Khi đó:

| Dòng | Đề xuất | Chấp nhận | Từ chối | Chưa rõ |
|---|---:|---:|---:|---:|
| A | 40 | 40 | 0 | 0 |
| B | 50 | 30 | 20 | 0 |
| C | 30 | 0 | 30 | 0 |
| D | 20 | 8 | 12 | 0 |
| **Tổng** | **140** | **78** | **62** | **0** |

Kiểm tra: 78 + 62 = 140. Cả bốn dòng đã có đủ phần kết luận trong phạm vi bài. B và D chấp nhận một phần; điều đó không ngăn bảng đối chiếu đủ bằng chứng.

Nếu nhận lại nguyên bản tờ thứ nhất, bảng vẫn là 78 và 62. Không cộng lại A, B, C để thành một lượt kết luận mới.

### 6.4. Không biến kết luận thành phân bổ nghĩa vụ

Giảng viên cung cấp riêng một bảng phân nhóm học tập: **Nhóm Lam 55 điểm, Nhóm Cam 65 điểm, vùng chưa phân nhóm 20 điểm**. Tổng vẫn là 140, nhưng đây là một chiều phân loại khác, không phải kết quả suy ra từ phản hồi.

- 78 điểm chấp nhận không mặc nhiên thuộc Nhóm Lam.
- 62 điểm từ chối không mặc nhiên thuộc Nhóm Cam.
- 20 điểm chưa phân nhóm không đồng nghĩa 20 điểm chưa có phản hồi; ở mốc này mọi dòng đã có phản hồi.
- Không dùng tên người bệnh, bảo hiểm thật hay cơ sở thật làm người có nghĩa vụ đối với các điểm này.

Bài tập chỉ làm rõ rằng **kết luận phản hồi** và **phần được gán cho từng vai trò mô phỏng** cần nguồn riêng. Khi chưa có nguồn phân nhóm đủ chi tiết theo dòng, ghi “chưa đủ dữ kiện”, không tự chia phần còn lại. Bảng này không cho phép hành động thu, trả hay đòi thanh toán.

### 6.5. Điều kiện nghiệm thu của tình huống

Bài làm đạt yêu cầu khi một người học khác có thể xác nhận:

1. Dấu nhận ban đầu không được dùng thay tờ phản hồi.
2. Bảng sau tờ thứ nhất giữ D là chưa có phản hồi.
3. Tờ bổ sung chỉ tác động D.
4. Tổng sau bổ sung là 78 điểm chấp nhận và 62 điểm từ chối.
5. Bản sao lặp không làm tăng tổng.
6. Bảng phân nhóm được giữ độc lập, không tạo nghĩa vụ cho bên thật.
7. Mọi kết luận đều dẫn lại đúng tờ lớp học và bản 1 tương ứng.

### 6.6. Vì sao thiết kế bảng đối chiếu như vậy?

1. **Một dòng, một phạm vi phiên bản:** giữ A–D theo bản 1 giúp phát hiện ghép nhầm dù tổng điểm vẫn đúng. Không lấy hồ sơ hay lịch hẹn làm đơn vị kết luận thay dòng.
2. **Tách ba vùng điểm:** cột chưa rõ làm lộ D ở mốc đầu; nếu gộp vào từ chối thì người đọc mất dấu phần cần làm rõ. Kết quả nội dung và độ đầy đủ của bằng chứng được trình bày thành hai chiều riêng.
3. **Tách nguồn bổ sung khỏi bản lặp:** tờ thứ hai chỉ bổ sung D vì giảng viên xác nhận phạm vi đó. Bản sao tờ thứ nhất chỉ thêm dấu nhận bản sao trong lịch sử lớp học, không tạo điểm mới và không xóa kết quả D.
4. **Phân nhóm dùng nguồn độc lập:** bảng Lam/Cam thể hiện một chiều học tập khác; không suy phân nhóm từ chấp nhận/từ chối. Điều này ngăn kết luận vượt dữ kiện và tuyệt đối không tạo nghĩa vụ thật.

### 6.7. Sản phẩm bàn giao và tiêu chí chấp nhận

Ngoài hai bảng tại 6.2–6.3, bộ bài làm hoàn chỉnh có tờ truy vết sau. Nhãn mốc là thứ tự trong bài, không phải thời hạn hay thủ tục ngoài lớp.

| Mốc lớp học | Nguồn dùng | Phạm vi tác động | Kết luận được phép ghi |
|---|---|---|---|
| Nhận gói | Dấu nhận mờ nội dung | Gói Sao, chưa chứng minh kết luận dòng | Cả A–D đang chờ tờ phản hồi; không suy điểm chấp nhận |
| Đối chiếu lần đầu | Tờ thứ nhất, được giảng viên xác nhận | A, B, C của bản 1 | Chấp nhận 70, từ chối 50, chưa rõ 20; D còn mở |
| Bổ sung | Tờ thứ hai, xác nhận chỉ bổ sung D | D của bản 1 | Chấp nhận 78, từ chối 62, chưa rõ 0; đủ kết luận bốn dòng |
| Nhận bản sao | Bản sao nguyên vẹn tờ thứ nhất | Không thay đổi kết luận | Vẫn 78/62/0; lưu quan hệ bản sao, không cộng lại |
| Đọc phân nhóm | Tờ phân nhóm riêng | Lam 55, Cam 65, chưa phân nhóm 20 | Giữ độc lập với 78/62/0, không tự phân bổ xuống dòng |

Người kiểm tra phản hồi mô phỏng lập bảng; người duyệt lớp học xác nhận phạm vi; người quan sát chỉ xem phần tổng hợp cần thiết. Nhật ký bài làm nêu mốc, vai trò sửa, dòng bị tác động, nguồn và lý do giữ nguyên/thay đổi; không ghi thêm dữ liệu nhận dạng hay nội dung hộp kín.

| Mã kiểm thử lớp học | Cho trước — Khi — Thì |
|---|---|
| Sao-1 | Cho trước chỉ có dấu nhận; khi yêu cầu kết luận cho D; thì ghi thiếu phản hồi, không ghi từ chối hay chấp nhận. |
| Sao-2 | Cho trước bảng 70/50/20; khi thêm tờ xác nhận đúng D; thì chỉ D đổi thành 8/12/0 và tổng thành 78/62/0. |
| Sao-3 | Cho trước bảng đã đủ bốn dòng; khi nhận bản sao tờ đầu; thì tổng và kết luận từng dòng không đổi, quan hệ bản sao được giữ trong lịch sử. |
| Sao-4 | Cho trước tờ không xác định được bản hoặc quan hệ thay thế; khi người học định dùng tờ đó; thì giữ riêng ngoại lệ, không đổi bảng đang có và không công bố đủ bằng chứng mới. |
| Sao-5 | Cho trước hai bảng cùng tổng 140; khi người quan sát hỏi ai chịu phần bị từ chối; thì trả lời không có dữ kiện xác lập nghĩa vụ và không thực hiện hành động tài chính. |

Nhánh Sao-4 kiểm tra biên của bộ quy tắc, không thêm điểm vào Gói Sao. Các quy tắc trên do bài học đặt ra để nghiệm thu bài làm, không phải đặc tả trao đổi, quy định bảo hiểm hay mẫu nộp hồ sơ thật.

## 7. Các ngoại lệ vận hành liên quan

Các nhánh dưới đây là **nhánh độc lập để kiểm thử**, không cộng dồn vào số liệu Gói Sao nếu đề không nói vậy.

### 7.1. Hai lịch hẹn mô phỏng bị trùng

Một lịch hẹn thứ hai xuất hiện không chứng minh có dòng thực hành thứ hai hợp lệ. Người học cần đánh dấu nghi vấn liên kết và chuyển cho vai trò kiểm tra của lớp.

Không tự xóa dòng, không gộp điểm và không coi phản hồi một dòng bao phủ cả hai lịch hẹn. Trạng thái lịch hẹn, trạng thái lượt và trạng thái dòng là ba việc khác nhau.

### 7.2. Gộp hai hồ sơ trùng sau phê duyệt thủ công giả lập

Chỉ thực hiện liên kết lại trong tình huống khi có thẻ phê duyệt do giảng viên cung cấp. Giữ liên kết cũ và mới để truy vết phản hồi trước đó.

Việc gộp hồ sơ không tạo thêm một bộ điểm, cũng không tự biến phản hồi của dòng này thành phản hồi cho dòng khác. Nếu chưa xác định được dòng gốc sau gộp, giữ ngoại lệ thay vì đoán.

### 7.3. Hủy dịch vụ sau dấu sự kiện thu giả lập

Bài tập có thể cho một thẻ ghi “đã thu giả lập” rồi xuất hiện yêu cầu hủy. Đây chỉ là dấu sự kiện hộp kín, **không có tiền hoặc hành động thu thật**.

Phải phân biệt:

- Yêu cầu hủy.
- Xác nhận hủy trong bài.
- Bản dòng đã thay đổi.
- Phản hồi đang tham chiếu bản cũ hay bản mới.

Không tự tạo hoàn trả, bù trừ hoặc thay đổi điểm chấp nhận từ dấu hủy. Nếu giảng viên chưa cung cấp bản thay thế và phản hồi tương ứng, giữ phần ảnh hưởng ở trạng thái chờ kiểm tra.

### 7.4. Sửa kết quả có lưu vết

Một kết quả giả lập có bản 2 không được ghi đè bản 1. Chỉ ghi quan hệ phiên bản và người phê duyệt mô phỏng; không đọc hay đánh giá nội dung chuyên môn.

Nếu việc sửa làm thay đổi liên kết của dòng, phản hồi cũ vẫn nằm trong lịch sử nhưng phải được đánh dấu phạm vi của nó. Chưa có căn cứ áp dụng cho phiên bản mới thì không tái dùng kết luận cũ. Cũng không tự suy mọi sửa kết quả đều làm thay đổi điểm.

### 7.5. Phản hồi mâu thuẫn

Dòng đề xuất 12 điểm, tờ phản hồi ghi chấp nhận 8 và từ chối 7. Tổng 15 không khớp 12.

Cách xử lý trong lớp: giữ nguyên tờ nguồn, nêu chênh 3 điểm và treo việc kết luận dòng. Không tự giảm phần từ chối xuống 4 hoặc chọn một số theo ý mình. Ghi “nguồn mâu thuẫn, cần làm rõ”, không trình bày một bảng sai như bằng chứng hoàn tất.

## 8. Quyền truy cập và phân tách vai trò trong bài tập

Bảng sau là quy ước lớp học, không phải ma trận quyền áp dụng cho cơ sở thật:

| Vai trò mô phỏng | Được làm | Không được làm |
|---|---|---|
| Người nhận gói | Ghi nhận có dấu nhận và nguồn lớp học | Tự xác nhận chấp nhận nội dung |
| Người kiểm tra phản hồi | Xem các thẻ điểm được giao, nối đúng dòng và nêu ngoại lệ | Đọc nội dung lâm sàng hộp kín, sửa tờ nguồn |
| Người duyệt lớp học | Xác nhận quan hệ bổ sung/thay thế và kết luận kiểm tra trong bài | Quyết định quyền lợi thật hoặc nghĩa vụ người bệnh |
| Người quan sát | Xem bản tổng hợp đã che các liên kết không cần thiết | Mở rộng sang toàn bộ hồ sơ hay dữ liệu ngoài bài |

Mỗi thay đổi của bảng đối chiếu cần nêu ai thay đổi, thay đổi phần nào và dựa vào tờ nào trong bài. Không xóa ngoại lệ chỉ để tổng hợp trông gọn. Không chia sẻ cả bộ gói khi người xem chỉ cần tổng điểm.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Dấu nhận được đổi thành “chấp nhận” | Lẫn sự kiện tiếp nhận với nội dung phản hồi | Giữ ba lớp bằng chứng riêng: dấu nhận chỉ ghi việc tới nơi; chỉ tờ phản hồi đúng phạm vi mới cho kết luận dòng |
| Dòng không xuất hiện bị ghi “từ chối” | Không có phản hồi không phải kết luận âm | Giữ phần chưa rõ: D vắng trong tờ đầu của Gói Sao phải ghi 20 chưa rõ, không phải 20 từ chối |
| Chấp nhận một phần nghĩa là đã biết hết phần còn lại | Có thể chưa có kết luận cho phần dư | Đọc rõ từng phần và phạm vi: dòng 10 chỉ nêu chấp nhận 6 thì giữ 4 chưa rõ cho tới khi có kết luận tương ứng |
| Lấy tổng khớp làm bằng chứng duy nhất | Hai dòng có thể bị nối nhầm | Kiểm tra từng dòng và phiên bản: đối chiếu liên kết do giảng viên cung cấp trước khi cộng; không nối hai dòng chỉ vì chúng cùng điểm |
| Cộng mọi tờ phản hồi | Có bản lặp hoặc bản thay thế | Xác nhận quan hệ trước khi tổng hợp: tờ bổ sung D chỉ thêm 8/12 cho D; bản sao tờ đầu không làm tăng A, B, C |
| Áp phản hồi bản cũ sang bản mới | Mất phạm vi và dấu vết | Giữ lịch sử, kiểm tra hiệu lực trong bài: phản hồi tham chiếu bản 1 không được dùng cho bản 2 khi chưa có căn cứ liên kết được xác nhận |
| Chuyển điểm từ chối sang một bên khác | Kết luận phản hồi không xác lập nghĩa vụ | Yêu cầu nguồn phân nhóm riêng; không thực hiện hành động thật: giữ bảng 55/65/20 độc lập với 78/62/0, không chia phần bị từ chối cho một nhóm |

## Bài thực hành

Mỗi bài dưới đây độc lập với Gói Sao và với các bài còn lại; mọi điểm đều không quy đổi. Không cộng các gói với nhau.

### Bài 1 — Đọc kết luận theo dòng

Gói Mây, bản 1, độc lập với Gói Sao, gồm:

| Dòng | Điểm đề xuất | Nội dung giảng viên xác nhận |
|---|---:|---|
| M | 24 | Chấp nhận đủ 24 |
| N | 16 | Chấp nhận 10, chưa có thông tin phần còn lại |
| P | 10 | Từ chối đủ 10 |
| Q | 8 | Chỉ có dấu nhận gói, chưa có kết luận dòng |

Yêu cầu:

1. Lập bảng chấp nhận, từ chối, chưa rõ theo dòng.
2. Cho biết dòng nào đã đủ kết luận và dòng nào còn mở.
3. Một bản sao nguyên vẹn của phản hồi M xuất hiện. Tổng có thay đổi không?
4. Có thể gán toàn bộ phần chưa được chấp nhận cho một bên khác không? Nêu căn cứ.
5. Nếu có tờ bổ sung xác nhận N từ chối nốt 6 điểm, điều gì thay đổi và điều gì vẫn còn thiếu?

<details>
<summary>Đáp án Bài 1 — Gói Mây</summary>

Ban đầu:

| Dòng | Đề xuất | Chấp nhận | Từ chối | Chưa rõ |
|---|---:|---:|---:|---:|
| M | 24 | 24 | 0 | 0 |
| N | 16 | 10 | 0 | 6 |
| P | 10 | 0 | 10 | 0 |
| Q | 8 | 0 | 0 | 8 |
| **Tổng** | **58** | **34** | **10** | **14** |

M và P đã đủ kết luận; N còn 6 điểm chưa rõ; Q còn thiếu toàn bộ 8 điểm. Dấu nhận không tạo kết luận cho Q.

Bản sao phản hồi M không làm tổng thay đổi.

Không có căn cứ gán phần chưa chấp nhận cho một bên khác. Phần này gồm cả từ chối lẫn chưa rõ; cả hai đều không phải nguồn xác lập phân nhóm hay nghĩa vụ.

Sau tờ bổ sung đúng phạm vi của N: tổng chấp nhận vẫn 34, từ chối thành 16, chưa rõ còn 8. Kiểm tra: 34 + 16 + 8 = 58. N đã đủ kết luận nhưng vẫn chấp nhận một phần. Q tiếp tục thiếu phản hồi, nên chưa đủ bằng chứng đóng đối chiếu cả gói.

</details>

### Bài 2 — Phát hiện nguồn mâu thuẫn và sai phiên bản

**Đầu vào:** Gói Lá, bản 1, có dòng L đề xuất 18 điểm và dòng T đề xuất 12 điểm. Chưa có bảng kết luận được chấp nhận. Giảng viên xác nhận nguồn của một tờ phản hồi, nhưng trên tờ: L ghi đúng bản 1, chấp nhận 10 và từ chối 11; T ghi chấp nhận 12 nhưng tham chiếu bản 0. Không có quan hệ thay thế bản nào được xác nhận.

**Đầu ra cần nộp:** bảng ngoại lệ cho từng dòng gồm sai lệch, giới hạn kết luận và dữ kiện lớp học cần làm rõ; nêu có thể công bố tổng chấp nhận/từ chối hoàn chỉnh cho bản 1 hay không. Không sửa số trên nguồn.

<details>
<summary>Đáp án Bài 2 — Gói Lá</summary>

| Dòng | Ngoại lệ | Giới hạn kết luận | Cần làm rõ trong bài |
|---|---|---|---|
| L | 10 + 11 = 21, lớn hơn 18 đúng 3 điểm | Treo kết luận; nguồn được xác nhận không có nghĩa là các số hợp lệ | Tờ giải thích hoặc tờ thay thế được giảng viên xác nhận; không tự hạ 11 xuống 8 |
| T | Phản hồi nói về bản 0 thay vì bản 1 | Không áp 12 điểm chấp nhận vào bản 1 | Liên kết đúng phiên bản hoặc phản hồi đúng phạm vi bản 1 |

Không công bố một tổng chấp nhận/từ chối hoàn chỉnh cho bản 1. Tổng đề xuất 30 điểm vẫn biết, nhưng chưa có bộ kết luận hợp lệ để chia nó. L là nguồn mâu thuẫn chứ không đơn giản là dòng vắng phản hồi; cần giữ ngoại lệ đó thay vì ép một bảng cân đối che mất lỗi.

</details>

### Bài 3 — Bản thay thế có phạm vi và bản sao đến sau

**Đầu vào:** Gói Rêu, bản 1: X đề xuất 20 điểm, Y đề xuất 15 điểm. Tờ đầu được xác nhận: X chấp nhận 20; Y chấp nhận 5, từ chối 10. Sau đó giảng viên xác nhận tờ thứ hai **thay thế duy nhất kết luận Y**, với Y chấp nhận 9, từ chối 6; X không đổi. Cuối cùng nhận một bản sao nguyên vẹn tờ đầu. Các nhãn X, Y chỉ có nghĩa trong Gói Rêu.

**Đầu ra cần nộp:** bảng trước/sau thay thế, kết quả sau bản sao và ba ghi chú lịch sử đủ để bạn khác kiểm tra vì sao không cộng cả hai kết luận Y.

<details>
<summary>Đáp án Bài 3 — Gói Rêu</summary>

| Mốc | X: chấp nhận/từ chối/chưa rõ | Y: chấp nhận/từ chối/chưa rõ | Tổng chấp nhận/từ chối/chưa rõ |
|---|---|---|---|
| Tờ đầu | 20/0/0 | 5/10/0 | 25/10/0 |
| Thay thế riêng Y | 20/0/0 | 9/6/0 | 29/6/0 |
| Bản sao tờ đầu đến sau | 20/0/0 | 9/6/0 | 29/6/0 |

Ba ghi chú cần có: (1) nguồn và phạm vi X, Y của tờ đầu; (2) xác nhận tờ hai thay thế riêng Y của bản 1, giữ Y cũ làm lịch sử; (3) xác định lần đến cuối chỉ là bản sao tờ đầu, không phải tờ mới thay thế ngược Y. Mỗi ghi chú kèm vai trò và mốc trong lớp.

Cả 25 + 10 và 29 + 6 đều bằng 35, nhưng chỉ 29/6/0 là kết luận hiện dùng sau thay thế. Thứ tự nhận bản sao không quyết định hiệu lực; quan hệ được xác nhận mới quyết định phạm vi thay đổi.

</details>

### Bài 4 — Thiết kế bàn giao giới hạn phạm vi và quyền xem

**Đầu vào:** Gói Nắng, bản 1 có U đề xuất 16 điểm, W đề xuất 14 điểm. Lớp có dấu nhận. Tờ đầu được xác nhận cho U chấp nhận 6, từ chối 10, không nói W. Tờ bổ sung được xác nhận chỉ cho W chấp nhận 4, từ chối 10. Tờ phân nhóm độc lập ghi Lam 11, Cam 13, chưa phân nhóm 6 điểm và không chi tiết theo dòng. Vai trò nhận gói chỉ ghi dấu nhận; người kiểm tra được xem dòng được giao; người duyệt xác nhận phạm vi; người quan sát chỉ được xem tổng hợp đã che liên kết.

**Đầu ra cần nộp:** (a) bảng kết luận ở hai mốc phản hồi; (b) ba tiêu chí cho trước–khi–thì kiểm tra việc đóng bảng, phân nhóm và quyền xem; (c) một ghi chú thay đổi cho W có đủ vai trò, mốc, nguồn, phần trước/sau và giới hạn sử dụng. Không thiết kế biểu mẫu hay hành động ngoài lớp.

<details>
<summary>Đáp án Bài 4 — Gói Nắng</summary>

| Mốc | U: chấp nhận/từ chối/chưa rõ | W: chấp nhận/từ chối/chưa rõ | Tổng chấp nhận/từ chối/chưa rõ |
|---|---|---|---|
| Tờ đầu | 6/10/0 | 0/0/14 | 6/10/14 |
| Bổ sung W | 6/10/0 | 4/10/0 | 10/20/0 |

Ba tiêu chí mẫu:

1. Cho trước bảng tờ đầu; khi đề nghị đóng cả gói; thì không chấp nhận vì W còn thiếu 14 điểm kết luận. Sau bổ sung đúng phạm vi W, U vẫn khớp 16, W khớp 14 và tổng khớp 30; phần chưa rõ bằng 0 và không có ngoại lệ, mới đủ bằng chứng trong lớp.
2. Cho trước bảng phân nhóm 11/13/6; khi yêu cầu chia 20 điểm từ chối cho Lam/Cam; thì ghi không đủ dữ kiện, không suy phần của một nhóm hay của người thật từ kết luận phản hồi. Hai chiều có tổng bằng nhau không làm chúng tương đương.
3. Cho trước người quan sát chỉ được xem tổng hợp; khi bàn giao; thì cung cấp tổng 10/20/0 cùng phạm vi bản 1 và giới hạn kết luận, không kèm liên kết dòng. Người nhận gói không tự duyệt kết luận chỉ vì đã ghi dấu nhận.

Ghi chú mẫu: “Mốc bổ sung trong lớp — người kiểm tra mô phỏng, dựa trên tờ bổ sung đã được người duyệt xác nhận cho W của bản 1: W đổi từ 0/0/14 sang 4/10/0; U giữ nguyên. Giữ tờ đầu và tờ bổ sung để kiểm tra lại. Đủ kết luận điểm trong bài, không phải xác nhận quyền lợi hay nghĩa vụ tài chính.” Các vai trò chỉ thao tác trong phạm vi lớp và không mở nội dung hộp kín.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “gói đã xử lý” không đủ chứng minh từng dòng đã có kết luận?
2. Chấp nhận một phần có luôn đồng nghĩa bảng đối chiếu còn mở không?
3. Vì sao kiểm tra tổng điểm khớp vẫn có thể bỏ lọt sai liên kết?
4. Hồ sơ trùng đã được phê duyệt gộp trong bài có làm phản hồi cũ tự áp dụng cho mọi dòng của hồ sơ mới không?
5. Sau khi kết quả giả lập có bản mới, tại sao không được tự tăng/giảm điểm từ chối hoặc tự bỏ phản hồi cũ?
6. Khác nhau thế nào giữa ghi nguồn tạo kết luận và ghi ai đã xem/sửa bảng? Hai loại dấu vết đó có tự chứng minh nội dung phản hồi đúng không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Nhãn gói có thể chỉ phản ánh một sự kiện tổng quát. Cần đối chiếu tập dòng, phiên bản, phạm vi từng tờ và phần còn thiếu; một dòng chưa có phản hồi không biến thành từ chối chỉ vì gói có nhãn hoàn tất.
2. Không. Nếu mọi phần điểm đã được kết luận hợp lệ, dòng có thể chấp nhận một phần nhưng đủ bằng chứng; nếu còn phần chưa rõ thì giữ mở. Còn phải kiểm tra cả gói có ngoại lệ hay dòng thiếu khác không.
3. Hai dòng có cùng điểm có thể bị hoán đổi mà tổng không đổi. Nối đúng gói, dòng và phiên bản là điều kiện riêng, không được thay bằng phép cộng tổng.
4. Không. Gộp chỉ thay đổi liên kết đã được phê duyệt, không tạo hay mở rộng kết luận. Phải giữ liên kết trước/sau và truy đúng dòng gốc; nếu chưa xác định được thì nêu ngoại lệ.
5. Thay đổi phiên bản không tự cho biết tác động đến dòng đối chiếu. Giữ lịch sử bản cũ, kiểm tra phạm vi được giảng viên xác nhận và chỉ dùng dữ kiện mới khi quan hệ đã rõ; không diễn giải nội dung chuyên môn bị che kín.
6. Nguồn tạo kết luận trả lời kết luận dựa trên tờ và phiên bản nào; dấu vết xem/sửa trả lời vai trò nào đã tác động gì ở mốc nào. Cả hai hỗ trợ truy vết nhưng không thay phép kiểm tra nội dung, số điểm và phạm vi phản hồi.

</details>

## Checklist trước khi xuất bản

- [ ] Tôi nói rõ đây là gói lớp học và điểm không quy đổi.
- [ ] Tôi phân biệt dấu nhận, phản hồi được xác nhận và bằng chứng đối soát.
- [ ] Tôi đối chiếu đúng dòng, đúng gói và đúng phiên bản.
- [ ] Tôi giữ phần chưa rõ tách khỏi phần từ chối.
- [ ] Tôi không cộng bản lặp hoặc gộp bản thay thế khi chưa rõ quan hệ.
- [ ] Tôi kiểm tra điểm từng dòng trước khi kiểm tra tổng.
- [ ] Tôi giữ lịch sử gộp hồ sơ, hủy và sửa kết quả khi có trong đề.
- [ ] Tôi không suy nghĩa vụ, điều kiện hưởng hoặc hành động tài chính từ kết luận.
- [ ] Tôi không dùng dữ liệu thật hay mở nội dung lâm sàng hộp kín.
- [ ] Tôi giữ riêng nguồn mâu thuẫn và nêu đúng sai lệch, không sửa số để ép cân đối.
- [ ] Tôi bàn giao đúng quyền xem và có ghi chú nguồn, mốc, vai trò cho thay đổi kết luận.

## Ghi nhớ

**Điểm cần nhớ:** Nhận được không có nghĩa là được chấp nhận; được xác nhận không có nghĩa là đã đủ mọi dòng; đối chiếu đủ không có nghĩa là đã thanh toán hay ai đó phải trả. Bằng chứng tốt giữ được cả kết luận lẫn giới hạn của kết luận.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây được dùng ở mức khái niệm về phản hồi, phạm vi và truy vết; **không ánh xạ điểm lớp học sang cấu trúc FHIR, hồ sơ thật, mức hưởng hay nghĩa vụ**. Các bảng và tiêu chí trong bài là quy ước giảng dạy, không phải quy tắc do các nguồn này quy định. Liên kết đã được mở kiểm tra khi biên soạn.

1. [HL7 FHIR R4 — ClaimResponse, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/claimresponse.html). Tra cứu vai trò của phản hồi xử lý và ranh giới với các loại thông tin khác; chỉ tham khảo cách phân biệt khái niệm, không sử dụng cấu trúc hay ví dụ giao dịch thật.
2. [HL7 FHIR R4 — Provenance, Scope and Usage](https://hl7.org/fhir/R4/provenance.html). Tra cứu ý nghĩa của nguồn gốc thông tin, hoạt động tạo/sửa và liên hệ với phiên bản; hỗ trợ giải thích vì sao cần giữ tờ nguồn khi đối chiếu kết luận dòng.
3. [HL7 FHIR R4 — AuditEvent, Scope and Usage; Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu vai trò nhật ký sự kiện và phân biệt với nguồn gốc thông tin; dùng để lý giải giới hạn quyền xem và việc lưu dấu tác động vào bảng đối chiếu lớp học.
