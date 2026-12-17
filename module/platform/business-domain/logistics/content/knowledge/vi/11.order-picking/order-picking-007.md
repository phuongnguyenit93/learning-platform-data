# Chia một đơn cho nhiều người lấy và tập kết về đúng đơn

> **Trọng tâm bài học:** chia một đơn thành các phần lấy song song nhưng vẫn chứng minh được từng phần trở về đúng phạm vi tập kết và đúng dòng nhu cầu. **Nguyên tắc cốt lõi:** chỉ lượng hàng tốt đã được tiếp nhận hợp lệ mới làm giảm lượng thiếu; người lấy báo xong, rổ đã đến và đơn đủ điều kiện chốt là ba kết quả khác nhau.

## Mục tiêu học tập

- Phân chia nhu cầu theo khu, dòng hoặc số lượng thành các nhiệm vụ không giao chồng phân bổ.
- Thiết kế liên kết đơn, phiên bản nhu cầu, nhiệm vụ, vật chứa và đích tập kết để truy được từng lần bàn giao.
- Tính lượng được chấp nhận, lượng thiếu và lượng ngoại lệ theo từng dòng thay vì theo tổng số chiếc.
- Xác định điều kiện chốt đơn khi có hàng hỏng, quét trùng, cập nhật đến muộn hoặc người lấy mất kết nối.
- Viết tiêu chí nghiệm thu cho lấy bù và xuất một phần, giữ riêng nội dung kiện, vận đơn, lần giao và số COD được duyệt.

Một đơn có hàng ở nhiều khu kho thường không nên chờ một người đi hết mọi vị trí. Kho có thể giao phần hàng thường cho một người, phần ở khu xa cho người khác và phần quản lý số sê-ri cho người thứ ba. Các phần được lấy song song rồi tập kết trước khi đóng gói. Cách làm này rút ngắn thời gian chờ khi tổ chức đúng, nhưng cũng tạo ra một rủi ro mới: từng người đều báo xong mà đơn vẫn thiếu hàng, bị lẫn hàng hoặc không ai chịu trách nhiệm xác nhận đủ đơn.

Bài này phân tích việc **tách công việc lấy hàng nhưng giữ nguyên khả năng kiểm soát một đơn**. Trọng tâm là phân công số lượng, nhận diện phần hàng, bàn giao tại điểm tập kết và xác định khi nào đơn thực sự đủ điều kiện chuyển sang đóng gói. Các quy tắc về quét mã, giao một phần, chứng từ và thu hộ được xem xét ở ranh giới với công đoạn sau, không đồng nhất chúng với việc lấy hàng.

Toàn bộ mã đơn, số lượng, thời điểm và chính sách minh họa dưới đây là dữ liệu giả định để học. Chúng không phải quy định bắt buộc cho mọi kho.

## 1. Tách công việc, không tách mất trách nhiệm với đơn

Giả sử một đơn có ba dòng hàng nằm ở ba khu. Nếu giao cả đơn cho một người, người đó tự giữ được ngữ cảnh toàn đơn nhưng phải di chuyển nhiều. Nếu giao cho ba người, mỗi người chỉ biết phần mình. Điểm tập kết phải thay thế việc “một người nhớ tất cả” bằng một cơ chế có bằng chứng:

- Ai được quyền lấy phần nào, với số lượng nào và ở phiên bản phân công nào?
- Hàng đang nằm trong vật chứa nào, do ai giữ và sẽ được đưa đến đâu?
- Phần đã về có đúng đơn, đúng mặt hàng, đúng lô hoặc sê-ri và đủ số lượng tốt hay không?
- Phần còn thiếu đang chờ người lấy, chờ bàn giao hay chờ xử lý ngoại lệ?
- Ai có quyền cho phép đóng gói hoặc xuất một phần khi chưa đủ đơn?

Không nên xem “ba nhiệm vụ đã hoàn thành” là bằng chứng thay thế cho “đơn đã tập kết đủ”. Một nhiệm vụ có thể hoàn thành thao tác lấy nhưng vật chứa chưa đến điểm tập kết. Hàng có thể đến đủ số lượng vật lý nhưng có một sản phẩm hỏng. Một lần quét lại cũng có thể làm màn hình hiển thị đủ trong khi thực tế vẫn thiếu.

**Nguyên tắc cốt lõi:** trạng thái của từng nhiệm vụ, tình trạng vật chứa và mức đáp ứng của đơn là ba góc nhìn liên quan nhưng không thay thế nhau.

## 2. Nhận diện đúng các đối tượng trước khi thiết kế luồng

| Đối tượng | Ý nghĩa trong bài | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Nhu cầu cần đáp ứng cho khách, gồm các dòng hàng và số lượng | Một đơn luôn chỉ có một kiện hoặc một vận đơn |
| Dòng đơn | Một mặt hàng cùng yêu cầu thực hiện, có thể kèm lô, hạn dùng hoặc sê-ri | Hai dòng cùng SKU luôn có thể gộp mà không kiểm tra yêu cầu |
| Nhiệm vụ lấy | Một phần công việc được giao cho người lấy, gắn với phân bổ cụ thể | Nhiệm vụ xong nghĩa là hàng đã được người tập kết chấp nhận |
| Phân bổ nguồn lấy | Cam kết lấy một lượng hàng từ vị trí, lô hoặc nguồn xác định | Nguồn đã giữ chỗ đồng nghĩa hàng đã được lấy ra |
| Vật chứa lấy hàng | Rổ, thùng nhựa hoặc xe có mã nhận diện, mang hàng giữa các công đoạn | Vật chứa lấy hàng chính là kiện giao cho khách |
| Lượt tập kết | Quá trình tiếp nhận các phần hàng cho một phạm vi thực hiện đơn | Một lần quét đến là đủ đóng toàn bộ lượt |
| Kiện hàng | Đơn vị được đóng gói để vận chuyển, có nội dung được xác nhận | Kiện đã đóng nghĩa là đã được đơn vị vận chuyển nhận |
| Vận đơn | Bản ghi dịch vụ vận chuyển và theo dõi giao nhận theo quy ước của hệ thống | Một vận đơn luôn tương ứng đúng một đơn hoặc đúng một kiện |
| Lần giao | Một lần thực hiện giao đến người nhận ở công đoạn cuối | Tập kết đủ tại kho đồng nghĩa lần giao thành công |

Kho có thể dùng thuật ngữ khác. Khi khảo sát, cần chốt quan hệ thực tế giữa các mã, không chỉ hỏi tên gọi. Đặc biệt, phải xác định mã nào được dán lên rổ nội bộ, mã nào lên kiện và mã nào xuất hiện trên bằng chứng giao hàng.

Trong bài, mỗi vật chứa lấy hàng chỉ mang hàng của **một đơn và một phạm vi tập kết** tại một thời điểm. Đây là lựa chọn minh họa giúp giảm nhầm lẫn. Kho cho phép xe nhiều ngăn phục vụ nhiều đơn phải bổ sung mã ngăn và quy tắc chống trộn ở cấp ngăn; quét mã xe chung không đủ để xác nhận đích của từng sản phẩm.

## 3. Quyết định đơn nào nên chia cho nhiều người

Chia nhỏ không mặc nhiên làm đơn nhanh hơn. Công việc có thể rút ngắn ở khâu đi lấy nhưng lại dồn hàng và tăng chờ tại điểm tập kết.

### 3.1 Những điều kiện nên cân nhắc

| Điều kiện vận hành | Lợi ích có thể có | Điều phải kiểm soát trước khi chia |
|---|---|---|
| Các dòng nằm ở các khu xa nhau | Giảm quãng đường một người phải đi | Đích tập kết, phương tiện và lịch chuyển hàng từ từng khu |
| Một phần cần quyền truy cập hoặc kỹ năng riêng | Người đủ thẩm quyền xử lý phần chuyên biệt | Không giao phần đó cho người không đủ điều kiện chỉ để cân bằng tải |
| Số lượng lớn, có thể chia nguồn rõ ràng | Nhiều người lấy đồng thời | Ranh giới số lượng, lô, vị trí; tránh cùng lấy một phân bổ |
| Có thời hạn xuất kho gần | Giảm thời gian lấy nếu còn năng lực tập kết | Phải đo cả thời gian chờ phần chậm nhất và chờ đóng gói |
| Hàng dễ lẫn hoặc nhiều sê-ri | Có thể chuyên môn hóa thao tác | Chi phí đối chiếu và nguy cơ đổi chéo khi hợp đơn |
| Điểm tập kết đang đầy | Ít hoặc không có lợi | Chưa phát hành thêm nhiệm vụ nếu không có nơi giữ hàng an toàn |

Trước khi chia, cần có đích tập kết hợp lệ, người tiếp nhận và cách tra cứu phần còn thiếu. Chia việc rồi mới đi tìm chỗ để hàng làm tăng nguy cơ để tạm ở lối đi, mất dấu vật chứa hoặc lấy lại lần hai vì tưởng chưa có hàng.

### 3.2 Ba cách chia thường gặp trong tình huống này

- **Theo khu kho:** mỗi người lấy phần của đơn trong khu phụ trách. Dễ gắn với tuyến di chuyển, nhưng phải xử lý việc một SKU được lấy từ nhiều khu.
- **Theo dòng đơn:** mỗi người nhận trọn một hoặc vài dòng. Dễ đối chiếu trách nhiệm theo dòng, nhưng có thể mất cân bằng nếu một dòng rất lớn.
- **Theo lượng của một dòng:** một dòng được chia thành các phần số lượng riêng. Hữu ích khi hàng nằm ở nhiều vị trí, nhưng cần ranh giới phân bổ rõ hơn để không lấy chồng.

Có thể kết hợp các cách, nhưng mỗi phần giao phải trả lời được: “nếu hai người cùng mở danh sách lúc này, họ có đang được quyền lấy cùng một lượng hàng không?”. Nếu câu trả lời không rõ, thiết kế phân công chưa sẵn sàng.

## 4. Các bất biến cần giữ khi chia nhiệm vụ

### 4.1 Không giao chồng cùng một phần nhu cầu

Với một dòng cần số lượng `Q`, tổng phần đang có quyền thực hiện không được vượt nhu cầu còn phải đáp ứng. Đơn vị kiểm soát không nhất thiết chỉ là SKU: còn có dòng đơn, lô, sê-ri, trạng thái chất lượng, đơn vị tính và phân bổ nguồn.

Ví dụ, dòng A cần 12 chiếc được giao thành A8 và A4. Hai phần này là hai phân bổ khác nhau. Không được giao cả hai người một nhiệm vụ “lấy A12” rồi yêu cầu họ tự thỏa thuận chia ngoài hệ thống.

Khi phát sinh lấy bù do hàng bị từ chối, cần mở một phần công việc thay thế có liên kết với ngoại lệ. Không đơn giản cộng thêm lượng mới vào phân công cũ mà không ghi lý do, vì lịch sử sẽ không giải thích được tại sao tổng hàng đã di chuyển lớn hơn nhu cầu ban đầu.

### 4.2 Không dùng số lần quét làm số lượng hàng mặc định

Một mã rổ quét ba lần vẫn có thể chỉ là một rổ. Một sự kiện được gửi lại sau mất mạng vẫn có thể chỉ là một thao tác. Ngược lại, hai sản phẩm cùng SKU không nhất thiết là quét trùng.

Quy tắc xác định trùng phải dựa vào định danh của lần thực hiện hoặc sự kiện, đối tượng nghiệp vụ và nội dung đã ghi nhận. Cần phân biệt:

- Gửi lại cùng một sự kiện: không cộng lại tác động số lượng.
- Hai thao tác hợp lệ khác nhau trên hai đơn vị hàng: được ghi nhận riêng.
- Hai sự kiện khác mã nhưng cùng tuyên bố hoàn thành một phần phân bổ: cần kiểm tra xung đột, không mặc nhiên cộng cả hai.
- Thao tác sửa sai: liên kết với bản ghi bị sửa, giữ lịch sử thay vì xóa dấu vết.

### 4.3 Hàng tập kết được chấp nhận mới đáp ứng nhu cầu

Trong tình huống này, một đơn vị chỉ được tính là đã đáp ứng tại điểm tập kết khi đã qua kiểm tra nhận diện, số lượng và điều kiện hàng theo quy tắc kho. Hàng hỏng hoặc chưa xác minh không được dùng để làm đơn “đủ”.

Với từng dòng, tại thời điểm chốt tập kết:

```text
Số còn thiếu = Nhu cầu còn hiệu lực - Số tốt đã được chấp nhận cho đúng dòng
Điều kiện đóng đủ = Mọi dòng còn hiệu lực có số còn thiếu bằng 0
                   và không còn ngoại lệ bắt buộc phải chặn
```

Không dùng công thức trên để tự cho phép số âm. Số chấp nhận vượt nhu cầu là một ngoại lệ cần xử lý, không phải cách bù cho dòng khác đang thiếu.

### 4.4 Không làm mất quyền kiểm soát khi chuyển người phụ trách

Đổi người lấy không chỉ là thay tên trên màn hình. Phải biết phần cũ đã lấy bao nhiêu, hàng ở đâu, vật chứa nào và người cũ còn có thể thao tác không. Nếu thiết bị cũ đang mất kết nối, chưa thể coi việc đổi tên là đã thu hồi được mọi quyền thực hiện ngoài hiện trường.

Việc giao lại cần dựa trên xác nhận dừng, kiểm kê phần đã lấy hoặc một quy trình cô lập rủi ro được kho phê duyệt. Không tạo hai người cùng có quyền lấy toàn bộ phần còn lại chỉ vì người đầu chưa trả lời.

## 5. Luồng nghiệp vụ từ phân công đến đủ đơn

```mermaid
flowchart TD
    A["Đơn được phép lấy hàng"] --> B["Chốt nhu cầu và phân bổ nguồn"]
    B --> C["Kiểm tra năng lực và đích tập kết"]
    C --> D["Tạo các nhiệm vụ không chồng phần"]
    D --> E["Người lấy nhận đúng nhiệm vụ và phiên bản"]
    E --> F["Lấy hàng và gắn vật chứa"]
    F --> G["Bàn giao phần hàng tại điểm tập kết"]
    G --> H["Đối chiếu đơn, dòng, mã hàng và số lượng"]
    H --> I{"Hợp lệ và đủ toàn đơn?"}
    I -->|Đúng phần nhưng chưa đủ| J["Giữ tại đúng vị trí và theo dõi phần thiếu"]
    J --> G
    I -->|Sai hoặc hỏng| K["Cô lập hàng và mở ngoại lệ"]
    K --> L["Quyết định sửa, lấy bù hoặc xin xuất một phần"]
    L --> G
    I -->|Đủ và không còn chặn| M["Chốt tập kết, cho phép đóng gói"]
    M --> N["Đối chiếu nội dung kiện trước bàn giao vận chuyển"]
```

Sơ đồ mô tả đường đi nghiệp vụ, không yêu cầu mọi kho dùng một hệ thống hay một sơ đồ trạng thái giống nhau. Trong vận hành thực tế, các nhiệm vụ chạy song song; điểm tập kết phải biết phần nào chưa đến mà không giữ toàn bộ đơn ở một trạng thái mơ hồ như “đang xử lý”.

### Điểm kiểm soát tối thiểu theo bước

| Bước | Bằng chứng cần có | Điều kiện chưa được chuyển tiếp |
|---|---|---|
| Phát hành nhiệm vụ | Mã đơn, dòng, phần lượng, nguồn, phiên bản, người nhận | Chưa xác định đích tập kết hoặc phân bổ bị chồng |
| Bắt đầu lấy | Nhiệm vụ còn hiệu lực, người đủ điều kiện | Nhiệm vụ đã bị thu hồi hoặc đơn bị giữ |
| Xác nhận lấy | Nguồn thực lấy, lượng, thuộc tính cần quản lý, vật chứa | Sai SKU, sai lô bắt buộc, sê-ri không phù hợp |
| Giao tại tập kết | Người giao/nhận hoặc bằng chứng tiếp nhận, mã vật chứa, vị trí | Không xác định được vật chứa thuộc phạm vi nào |
| Chấp nhận phần | Lượng tốt nhận vào đúng dòng và kết quả kiểm tra | Hàng chưa kiểm, hỏng hoặc sai đích |
| Chốt toàn đơn | Đối chiếu mọi dòng và ngoại lệ còn mở | Thiếu phần, vượt lượng, xung đột hoặc cần phê duyệt |
| Chuyển đóng gói | Mã lượt tập kết và nội dung được phép đóng | Chưa chốt hoặc có thay đổi làm mất hiệu lực kết quả chốt |

## 6. Thiết kế bản ghi phân công và vật chứa

Một danh sách gồm tên người và mã đơn là chưa đủ. Nếu cả ba người đều thấy cùng mã đơn, hệ thống vẫn phải phân biệt được phần nào là của từng người.

### 6.1 Thông tin cho một phần công việc

| Nhóm thông tin | Nội dung cần chốt | Vì sao quan trọng |
|---|---|---|
| Danh tính | Mã nhiệm vụ, mã đơn, dòng đơn, phiên bản phân công | Chống ghi nhận vào nhiệm vụ cũ hoặc nhầm đơn giống tên khách |
| Phạm vi | SKU, số lượng, đơn vị tính, lô/sê-ri nếu bắt buộc | Chỉ rõ phần được quyền lấy, không giao việc bằng mô tả mơ hồ |
| Nguồn | Vị trí và phân bổ đang giữ chỗ | Phát hiện lấy sai nguồn hoặc nguồn không còn khả dụng |
| Trách nhiệm | Người/nhóm nhận, thời điểm nhận, quyền đổi người | Xác định ai đang xử lý và ai có quyền chuyển giao |
| Đích | Điểm tập kết, phạm vi tập kết, mã vị trí/ngăn | Không đưa hàng về chỉ dựa vào trí nhớ |
| Thực hiện | Lượng lấy, lượng giao, lượng nhận tốt, lượng từ chối | Phân biệt hoàn thành thao tác với đáp ứng nhu cầu |
| Ngoại lệ | Thiếu nguồn, hỏng, sai hàng, hủy, chờ xác minh | Cho phép theo dõi phần chưa giải quyết thay vì đóng giả |

Không phải kho nào cũng cần hiển thị tất cả trường trên một màn hình. Tuy nhiên, nếu một trường không được ghi nhận ở đâu cả, cần chỉ rõ bằng chứng thay thế và người chịu trách nhiệm cung cấp bằng chứng đó.

### 6.2 Ràng buộc với vật chứa và đích tập kết

Một vật chứa đang mở phải có đích rõ ràng. Trong giả định một rổ cho một đơn của bài này, không được tái gán rổ sang đơn mới khi hàng cũ còn trong rổ hoặc lần bàn giao cũ chưa giải quyết xong.

Tại điểm nhận, thao tác phù hợp có thể gồm quét mã vật chứa, xác nhận vị trí tập kết và đối chiếu nội dung. Nếu mã vị trí được thay đổi, cần xử lý các rổ đang đi đường: giữ hiệu lực vị trí cũ đến khi bàn giao, hoặc hướng dẫn chuyển đích có xác nhận. Không chỉ sửa bảng đích rồi để thiết bị cũ tiếp tục hướng dẫn người lấy đến nơi đã được tái sử dụng.

Nếu phải chuyển hàng sang rổ khác, ghi nhận quan hệ rổ nguồn, rổ đích, nội dung chuyển, người thực hiện và kết quả kiểm. Một lần quét rổ đích không chứng minh toàn bộ hàng nguồn đã sang đúng nếu không có quy tắc kiểm đếm tương ứng.

## 7. Sản phẩm mẫu: ba người lấy cho một đơn

### 7.1 Dữ kiện và quy ước

Đơn `DH-481`, phiên bản nhu cầu `V1`, được yêu cầu xuất đủ trong ví dụ này. Mọi số lượng đều tính bằng **chiếc**; không có đổi thùng sang chiếc. A và B không yêu cầu theo dõi sê-ri; C bắt buộc khớp sê-ri được phân bổ. Đích tập kết là ngăn `TK-18`, phạm vi `TK-DH481-V1`. Chưa có kiện hoặc vận đơn được phát hành cho số hàng này.

| Dòng | Mặt hàng | Nhu cầu | Yêu cầu đặc biệt |
|---|---|---:|---|
| 10 | A | 12 | Đúng SKU và tình trạng tốt |
| 20 | B | 8 | Đúng SKU và tình trạng tốt |
| 30 | C | 2 | Hai sê-ri C-901 và C-902 |
| **Tổng** | | **22** | Tổng này chỉ hỗ trợ đối chiếu; vẫn phải đủ từng dòng |

Phân công ban đầu gồm ba nhiệm vụ. Mỗi nhiệm vụ có một rổ riêng và phải về cùng phạm vi tập kết:

| Nhiệm vụ | Người | Nguồn | Phần được giao | Rổ | Tổng chiếc |
|---|---|---|---|---|---:|
| NV-01 | An | Khu K1 | A: 8; B: 3 | RO-101 | 11 |
| NV-02 | Bình | Khu K2 | A: 4; B: 5 | RO-102 | 9 |
| NV-03 | Chi | Khu kiểm soát | C-901: 1; C-902: 1 | RO-103 | 2 |

Phân bổ thỏa `A = 8 + 4 = 12`, `B = 3 + 5 = 8`, `C = 1 + 1 = 2`. NV-01 và NV-02 cùng lấy A, B nhưng không cùng lấy một phần phân bổ nguồn. Cả ba rổ đều gắn với `DH-481/V1`, không chỉ với tên người lấy.

### 7.2 Diễn biến tiếp nhận

Các mốc dưới đây là thứ tự minh họa trong một ca, không phải cam kết thời gian xử lý chung:

1. **09:00:** phát hành ba nhiệm vụ sau khi giữ được ngăn TK-18.
2. **09:07:** An giao RO-101; người nhận xác nhận A8 và B3 đều tốt.
3. **09:09:** Chi giao RO-103; cả C-901 và C-902 khớp, được chấp nhận.
4. **09:10:** Bình báo đã lấy xong A4 và B5, nhưng RO-102 còn đang vận chuyển nội bộ. Đơn chưa được coi là đủ tại tập kết.
5. **09:13:** RO-102 được nhận. A4 tốt, B4 tốt và B1 hỏng. B1 được chuyển vào khu ngoại lệ có ghi nhận, không để chung với hàng sẵn sàng đóng.
6. **09:15:** sau khi xác nhận nguồn khác phù hợp, kho phát hành nhiệm vụ lấy bù `NV-04` cho B1, liên kết ngoại lệ của NV-02. Đây là phần thay thế, không tăng nhu cầu dòng B lên 9.
7. **09:20:** B1 thay thế được giao, kiểm tra tốt và chấp nhận. Lượt tập kết được chốt đủ sau khi kiểm tra không còn chặn khác.

Ở bước 5, cần giữ hai sự thật: Bình đã di chuyển B5 đến tập kết, nhưng chỉ B4 được chấp nhận cho đơn. Việc ghi B1 hỏng không có nghĩa tự động đưa sản phẩm đó trở lại tồn khả dụng để người khác lấy tiếp.

### 7.3 Bảng nhận hàng theo dòng sau mỗi lần bàn giao

| Sau lần nhận | A tốt lũy kế / 12 | B tốt lũy kế / 8 | C tốt lũy kế / 2 | Kết luận |
|---|---:|---:|---:|---|
| RO-101 | 8 | 3 | 0 | Thiếu A4, B5, C2 |
| RO-103 | 8 | 3 | 2 | Thiếu A4, B5 |
| RO-102 | 12 | 7 | 2 | Thiếu B1; có B1 hỏng bị từ chối |
| Rổ lấy bù của NV-04 | 12 | 8 | 2 | Đủ từng dòng; có thể chốt nếu không còn chặn |

Tại thời điểm trước lấy bù, tổng hàng tốt là `12 + 7 + 2 = 21`, không phải 22. Tổng hàng vật lý đã được đưa đến là 22, trong đó một chiếc không đạt. Sau lấy bù, hàng vật lý đã nhận qua các lần là 23; trong đó 22 chiếc được chấp nhận cho đơn và 1 chiếc hỏng thuộc luồng ngoại lệ.

```text
Hàng đã nhận vật lý qua toàn bộ quá trình = 11 + 2 + 9 + 1 = 23
Hàng tốt được chấp nhận cho DH-481       = 12 + 8 + 2     = 22
Hàng bị từ chối và quản lý riêng          = 1
Đối chiếu phạm vi ví dụ                   = 23 = 22 + 1
```

Đẳng thức này đúng cho phạm vi ví dụ, nơi không có hàng trả ngược khỏi tập kết, chuyển sang đơn khác hoặc điều chỉnh kiểm đếm. Nếu có các chuyển động đó, sổ theo dõi phải thể hiện riêng, không ép số liệu về công thức bằng một dòng sửa tay không có lý do.

### 7.4 Những kết luận không được rút ra

- Không kết luận đơn đủ ở 09:10 chỉ vì cả ba người báo xong.
- Không cho rằng Bình lấy thừa chỉ vì tổng lượng lấy ban đầu và lấy bù của dòng B là 9. Một chiếc đã bị từ chối có bằng chứng.
- Không tính một sản phẩm A thừa làm bù cho một sản phẩm B thiếu, kể cả tổng số chiếc vẫn là 22.
- Không coi việc hoàn tất NV-04 là bằng chứng đã nhận B1; vẫn phải có tiếp nhận tại TK-18.
- Không ghi khách đã nhận đủ hoặc đã thu đủ COD từ kết quả tập kết trong kho.

### 7.5 Sản phẩm BA bàn giao và lý do thiết kế

Bảng nhận hàng ở mục 7.3 là sổ đối chiếu đầu ra của ca; bảng quyết định dưới đây là quy tắc kèm theo để người tập kết áp dụng nhất quán từ nhận phần đầu đến chốt cuối. Các quy tắc dành riêng cho phạm vi DH-481/V1 và chính sách xuất đủ đã nêu, không tự cho phép xuất một phần.

| Điều kiện quan sát | Quyết định cho lượng và trạng thái | Bằng chứng phải giữ |
|---|---|---|
| RO-101 đúng đích TK-18, A8/B3 tốt, sự kiện chưa áp dụng | Chấp nhận A8/B3; lượt tập kết còn thiếu A4/B5/C2 | Sự kiện nhận, rổ, dòng, lượng tốt, người nhận, vị trí |
| RO-103 có đúng C-901/C-902 và chưa được nhận ở nơi khác | Chấp nhận C2; còn thiếu A4/B5 | Hai sê-ri gắn với dòng 30 và phạm vi TK-DH481-V1 |
| NV-02 báo lấy xong nhưng chưa có tiếp nhận RO-102 | Chỉ đổi tiến độ nhiệm vụ; không tăng lượng tốt tại tập kết | Xác nhận lấy, vật chứa đang đi đường, người giữ trách nhiệm |
| RO-102 đến với A4/B4 tốt và B1 hỏng | Chấp nhận A4/B4; giữ chốt vì thiếu B1; cô lập chiếc hỏng | Biên nhận lượng tốt và lượng từ chối, mã ngoại lệ liên kết NV-02 |
| B1 lấy bù của NV-04 được nhận tốt đúng ngoại lệ | Chấp nhận B1; đạt A12/B8/C2; người có quyền chốt nếu hết chặn | Liên kết nhiệm vụ thay thế, bằng chứng nhận và quyết định chốt |
| Sự kiện nhận cũ được gửi lại nguyên vẹn ở bất cứ bước nào | Trả kết quả đã áp dụng; lượng và điều kiện chốt không đổi | Định danh sự kiện gốc cùng dấu vết các lần truyền |

**Ba quyết định thiết kế cần giải thích khi bàn giao:**

1. **Đếm theo dòng và chất lượng, không theo số người hoặc tổng chiếc.** Nhờ vậy A13/B7/C2 không thể thay thế A12/B8/C2, và B1 hỏng không che phần còn thiếu dù đã đến kho đủ 22 chiếc.
2. **Gắn vật chứa với đơn, phiên bản và ngăn nhận.** Cả RO-101, RO-102, RO-103 có cùng đích nghiệp vụ nhưng khác người giữ; kiểm đích lúc nhận phát hiện rổ đúng mã bị đặt nhầm ngăn trước khi cộng lượng.
3. **Mở nhiệm vụ lấy bù liên kết ngoại lệ, không sửa nhu cầu.** NV-04 giải quyết B1 chưa được đáp ứng mà vẫn giải thích được 23 chiếc nhận vật lý, 22 chiếc tốt và 1 chiếc hỏng. Nhật ký vì thế đủ cơ sở truy trách nhiệm, không quy nhầm chiếc hỏng thành nhu cầu tăng thêm.

**Nhánh ngoại lệ hoàn chỉnh:** nếu không có nguồn B1 thay thế, NV-04 chưa được phát hành; lượt tập kết giữ A12/B7/C2 và trạng thái chờ quyết định. Người có thẩm quyền chọn chờ nguồn hoặc duyệt phạm vi xuất một phần; nhân viên không tự xóa lượng thiếu. Nếu duyệt xuất trước, phải ghi riêng B1 còn lại và chuyển phạm vi được duyệt sang đóng gói, chứng từ và xác nhận tiền thu theo mục 11; lịch sử B1 hỏng vẫn giữ nguyên.

## 8. Trạng thái ở ba cấp và điều kiện chuyển

Tên trạng thái có thể khác giữa các kho. Điều quan trọng là ý nghĩa và bằng chứng chuyển trạng thái phải nhất quán.

### 8.1 Cấp nhiệm vụ lấy

| Trạng thái minh họa | Ý nghĩa | Bằng chứng/điều kiện chuyển |
|---|---|---|
| Đã giao | Phần công việc có người hoặc nhóm nhận trách nhiệm | Phân công còn hiệu lực và không chồng phần |
| Đang lấy | Người nhận bắt đầu thực hiện | Xác nhận bắt đầu đúng phiên bản |
| Đã lấy, chờ giao | Có hàng trong vật chứa, chưa được điểm tập kết nhận | Lượng thực lấy và mã vật chứa được ghi nhận |
| Đã bàn giao | Điểm tập kết đã xác nhận nhận phần hàng | Biên nhận hoặc sự kiện tiếp nhận tương ứng |
| Có ngoại lệ | Một phần không thực hiện được hoặc không đạt | Mã nguyên nhân, lượng ảnh hưởng, người xử lý |
| Đã hủy/thu hồi | Phần chưa thực hiện không còn quyền tiếp tục | Thu hồi có hiệu lực và xử lý rõ phần đã lấy nếu có |

Không bắt buộc mọi ngoại lệ đều đưa cả nhiệm vụ về một trạng thái duy nhất. Một nhiệm vụ có thể bàn giao phần tốt và còn một lượng ngoại lệ; mô hình phải thể hiện được hai thông tin này thay vì chọn một nhãn làm mất phần còn lại.

### 8.2 Cấp vật chứa và cấp tập kết

Vật chứa có thể đang lấy, đang đi đường, đã nhận, đang giữ ngoại lệ hoặc đã rỗng để tái sử dụng. Tập kết có thể chưa có hàng, đã nhận một phần, đang chờ xử lý, đủ chờ chốt hoặc đã chốt. Một vật chứa rỗng sau chuyển hàng không có nghĩa đơn bị xóa nội dung; nội dung đã được chuyển sang vị trí khác phải còn truy vết.

Điều kiện “đã chốt” cần xét đồng thời:

1. Nhu cầu và phiên bản đang có hiệu lực đã rõ.
2. Mọi dòng có đúng lượng tốt được chấp nhận, không vượt mức.
3. Các lô hoặc sê-ri bắt buộc khớp yêu cầu, không bị dùng cho hai đơn.
4. Không còn vật chứa chưa xác minh có thể làm thay đổi nội dung đang chốt.
5. Các ngoại lệ có ảnh hưởng đến khả năng xuất đã được giải quyết hoặc có quyết định có thẩm quyền.
6. Có người hoặc cơ chế chịu trách nhiệm chốt và dấu vết thời điểm chốt.

Nếu phát hiện sai sau khi chốt nhưng trước đóng gói, cần quy trình mở lại hoặc đảo xác nhận có kiểm soát. Không sửa lượng trong nền mà để trạng thái “đã chốt” giữ nguyên như chưa từng có thay đổi.

## 9. Quét trùng, cập nhật sai thứ tự và mất kết nối

### 9.1 Nhật ký quét phải giúp tái dựng sự việc

Tối thiểu cần biết sự kiện nào, do ai hoặc thiết bị nào ghi nhận, tác động lên nhiệm vụ/vật chứa/dòng nào, lượng bao nhiêu, diễn ra tại đâu và thuộc phiên bản nào. Nên phân biệt thời điểm thao tác ngoài hiện trường với thời điểm hệ thống nhận được thông tin.

| Trường hợp | Diễn giải sai dễ gặp | Quy tắc nghiệp vụ cần chốt |
|---|---|---|
| Quét RO-101 lần nữa do chưa thấy phản hồi | Cộng thêm A8 và B3 | Nếu là gửi lại cùng xác nhận đã được nhận, phản hồi kết quả cũ, không cộng lượng lần nữa |
| Quét một chiếc B mới trong cùng rổ | Chặn vì thấy cùng SKU B | Phân biệt thao tác mới với gửi lại; kiểm tra phần còn được phép nhận |
| Sự kiện “đã lấy” đến sau “đã bàn giao” | Hạ trạng thái rổ về đang lấy | Lưu lịch sử hợp lệ nhưng không làm lùi trạng thái hiện tại một cách máy móc |
| Thiết bị gửi bản ghi phiên bản cũ sau khi thu hồi | Coi đây là phần mới hợp lệ | Giữ bằng chứng, chặn tự động cộng và mở kiểm tra xung đột |
| Quét đúng mã rổ ở sai ngăn | Đánh dấu đã về vì chỉ kiểm mã rổ | Chặn hoặc yêu cầu quy trình chuyển đích có xác nhận |

“Không làm lùi trạng thái” không có nghĩa bỏ qua mọi thông tin đến muộn. Một bản ghi đến muộn có thể tiết lộ sai số lượng hoặc sai sê-ri. Khi nội dung mâu thuẫn, phải mở ngoại lệ thay vì chỉ giữ nhãn trạng thái cao hơn và bỏ qua sự thật mới.

### 9.2 Một chuỗi gửi lại trong tình huống DH-481

Người nhận xác nhận RO-101 có A8, B3. Thiết bị đã ghi sự kiện `GN-101`, nhưng phản hồi bị gián đoạn nên gửi lại `GN-101` lần hai. Hệ thống phải nhận ra hai lần truyền cùng chỉ một xác nhận. Lượng tốt của đơn vẫn là A8, B3, không thành A16, B6.

Nếu lần truyền sau cùng mã `GN-101` nhưng ghi B4, đây không còn là gửi lại nguyên vẹn. Cần báo xung đột nội dung và kiểm tra. Không được tùy ý chọn số lớn hơn, lấy bản đến sau hoặc cộng cả hai mà không có quy tắc sửa sai.

### 9.3 Chính sách khi thiết bị mất kết nối

Cần xác định trước thao tác nào được phép khi mất mạng: chỉ xem nhiệm vụ đã tải, tiếp tục lấy trong phạm vi đã giao, ghi tạm bàn giao hay phải dừng ở điểm kiểm soát. Mỗi kho lựa chọn theo rủi ro và khả năng đối soát, nhưng không được gọi một bản ghi cục bộ chưa đồng bộ là xác nhận cuối cùng của toàn hệ thống.

Ví dụ, Bình đã tải NV-02 rồi mất mạng. Người điều phối không được vội tạo một NV-02 tương đương cho người khác chỉ vì chưa thấy tiến độ. Cần liên hệ hoặc xác minh tại hiện trường, thu hồi có kiểm soát và xử lý hàng Bình đã lấy. Nếu bắt buộc giao lại trong tình huống chưa rõ, quy trình phải cô lập phần trùng tiềm năng và chặn chốt đơn cho đến khi kiểm tra xong.

Sau khi kết nối lại, các bản ghi được kiểm tra với phiên bản phân công, phần lượng đã xác nhận và quyết định thu hồi. Có thể cần đưa vào hàng chờ xác minh thay vì tự động áp dụng tất cả. Người dùng phải thấy rõ “đã ghi trên thiết bị”, “đã đồng bộ” và “đã được chấp nhận nghiệp vụ” là các mức khác nhau.

## 10. Ngoại lệ tại điểm tập kết và người ra quyết định

| Ngoại lệ | Hành động ngay | Điều kiện để tiếp tục | Vai trò quyết định minh họa |
|---|---|---|---|
| Chưa về đủ phần | Giữ hàng đúng ngăn, chỉ rõ nhiệm vụ và lượng còn thiếu | Nhận đủ hoặc có phương án xuất một phần được duyệt | Điều phối kho; thẩm quyền xuất một phần theo chính sách |
| Sai đơn hoặc sai rổ | Dừng nhận vào đơn đích, giữ nguyên bằng chứng nhận diện | Xác minh đích đúng và ghi chuyển có kiểm soát | Người phụ trách tập kết |
| Đúng SKU nhưng sai lô bắt buộc | Cách ly phần sai, không tính đáp ứng | Có hàng đúng yêu cầu hoặc thay đổi yêu cầu được phép | Bộ phận có quyền xác nhận yêu cầu lô |
| Sê-ri đã được chấp nhận ở nơi khác | Chặn chấp nhận lần hai và kiểm tra hàng thật | Xác minh quyền sở hữu/đích thực tế và điều chỉnh có dấu vết | Giám sát cùng bên quản lý hàng kiểm soát |
| Hàng hỏng | Tách khỏi phần tốt, ghi lượng và tình trạng | Lấy bù hoặc quyết định khác hợp lệ | Bộ phận xử lý chất lượng/giám sát theo quy trình |
| Thừa lượng | Giữ phần thừa ngoài lượng đã chấp nhận | Xác minh nhầm đếm, nhầm nguồn hay lấy thừa; hoàn trả có chứng từ | Giám sát kho |
| Đổi hoặc hủy đơn giữa lúc lấy | Giữ chuyển tiếp, xác định hàng đã lấy/đã nhận | Chốt nhu cầu mới và cách xử lý từng phần cũ | Bên có thẩm quyền đổi/hủy và điều phối kho |
| Ngăn tập kết không còn dùng được | Dừng đổ hàng vào ngăn, xác định vị trí mới | Chuyển đích và các rổ đi đường đã được cập nhật/xác nhận | Điều phối điểm tập kết |

Các vai trò trong bảng là ví dụ phân trách nhiệm, không phải sơ đồ tổ chức bắt buộc. Khi xây yêu cầu, phải ghi tên vai trò thực tế có quyền quyết định, người thay thế khi vắng mặt và bằng chứng cần lưu. “Nhờ quản lý xử lý” không đủ nếu không biết quản lý được phép quyết định điều gì.

### Một đơn bị sửa khi các người lấy đang làm

Giả sử khách được chấp thuận giảm dòng B từ 8 xuống 6 khi RO-101 đã được nhận và NV-02 đang lấy. Không được chỉ đổi nhu cầu về 6 rồi xem phần B đã lấy thừa như lỗi của người lấy.

Cần ghi nhận phiên bản nhu cầu mới, xác định B3 đã nhận và phần của NV-02 đang ở đâu, thu hồi phần chưa thực hiện nếu có thể, rồi quyết định cách xử lý hàng đã lấy. Mọi bản ghi V1 đến muộn phải được đối chiếu với quyết định này. Nếu không xác định được lượng ngoài hiện trường, đơn phải ở trạng thái chờ xác minh chứ không được tự chốt theo con số mới trên màn hình.

## 11. Từ tập kết sang kiện, vận đơn và giao một phần

### 11.1 Điểm chốt tập kết phải gắn được với nội dung đóng gói

Sau khi DH-481 có A12, B8, C2 tốt, công đoạn đóng gói cần biết chính xác nội dung đã chốt. Nếu chia thành hai kiện, mỗi kiện phải có bảng nội dung và tổng các kiện phải đối chiếu về các dòng được phép xuất của đơn.

Ví dụ một phương án đóng gói giả định:

| Kiện | A | B | C | Tổng chiếc |
|---|---:|---:|---:|---:|
| K-481-1 | 8 | 3 | 0 | 11 |
| K-481-2 | 4 | 5 | 2 | 11 |
| **Tổng** | **12** | **8** | **2** | **22** |

Hai kiện không bắt buộc giữ nguyên cách chia theo rổ. Trong ví dụ, B1 lấy bù được đưa vào kiện thứ hai cùng với B4 tốt đã nhận từ RO-102. Lịch sử phải cho phép truy từ nội dung kiện về các phần được chấp nhận, không đưa chiếc B hỏng vào kiện chỉ vì nó từng nằm trong RO-102.

Khi một rổ được dùng lại sau đóng gói, quan hệ lịch sử giữa rổ, đơn và phần hàng không được bị ghi đè mất. Cũng không được dùng mã rổ cũ làm bằng chứng khách nhận hàng; bằng chứng giao hàng phải tham chiếu đúng đối tượng giao nhận theo quy trình vận chuyển.

### 11.2 Nếu chỉ đủ 21 chiếc và xin xuất trước

Ở bước trước lấy bù, kho có A12, B7, C2 tốt. Vì ví dụ đang yêu cầu xuất đủ, thiếu B1 phải chặn chuyển sang đóng gói đủ đơn. Nếu có chính sách cho phép xuất trước, cần quyết định có thẩm quyền và xác định rõ:

- Xuất A12, B7, C2 trong phạm vi nào; B1 còn lại được chờ, hủy hay thực hiện tiếp?
- Có tạo lượt thực hiện riêng cho phần còn lại không, và liên kết với đơn ban đầu như thế nào?
- Nội dung kiện, chứng từ và vận đơn thể hiện lượng thực xuất ra sao?
- Khi nào được thông báo khách và ai chịu trách nhiệm về cam kết phần còn thiếu?
- Giá trị thanh toán, phí và COD được xác nhận lại theo quy tắc nào?

Không tự giảm COD theo tỷ lệ `21/22`. Các mặt hàng có giá khác nhau; phí, khuyến mại và phương án thanh toán cũng có thể không phân bổ theo số chiếc. Bên có quyền phải xác nhận số tiền phải thu tương ứng với phạm vi giao, rồi mới chuyển thông tin đó sang vận chuyển và đối soát.

### 11.3 Giao một phần ở cửa khách không sửa lịch sử tập kết

Một đơn có thể đã tập kết đủ và xuất đủ hai kiện, nhưng người nhận chỉ nhận một kiện ở lần giao đầu. Đó là kết quả giao nhận, không phải bằng chứng rằng một người lấy đã thiếu hàng trong kho.

Để tìm đúng điểm lệch, cần nối chuỗi: phần lấy được chấp nhận → nội dung kiện → bàn giao vận chuyển → lần giao và bằng chứng giao hàng → bảng kê COD. Nếu bảng kê thu hộ thấp hơn số phải thu, không tự kết luận nguyên nhân là thiếu hàng khi tập kết. Cần kiểm tra phạm vi thực giao, thỏa thuận thu, bằng chứng thu và ghi nhận nộp tiền.

Ngược lại, nếu có bằng chứng một dòng thiếu ngay trước đóng gói nhưng hệ thống vẫn đánh dấu xuất đủ, sai lệch đó phải được truy về điểm chốt hoặc đóng gói. Việc kết nối dữ liệu giúp xác định trách nhiệm theo lần bàn giao, thay vì quy toàn bộ thiếu hàng và lệch tiền cho người giao cuối cùng.

## 12. Tiêu chí nghiệm thu cho việc chia và hợp lại đúng đơn

Các tiêu chí dưới đây được viết để người vận hành có thể kiểm bằng dữ kiện quan sát được. Chúng tập trung vào ranh giới nghiệp vụ, không quy định cách triển khai phần mềm.

| Mã | Tình huống kiểm | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Dòng A12 được chia A8 và A4 | Hai nhiệm vụ có phần phân bổ riêng; không người nào có quyền lấy A12 lần nữa |
| NT-02 | RO-101 về trước hai rổ còn lại | Chỉ A8, B3 được chấp nhận; đơn hiển thị rõ phần còn thiếu, chưa cho chốt đủ |
| NT-03 | NV-02 báo lấy xong nhưng chưa bàn giao | Tiến độ lấy được cập nhật nhưng lượng tập kết tốt chưa tăng |
| NT-04 | Nhận RO-102 có A4 tốt, B4 tốt, B1 hỏng | Chấp nhận A4, B4; tách B1 ngoại lệ; đơn còn thiếu B1 |
| NT-05 | Sự kiện GN-101 được truyền lại nguyên vẹn | Không tăng số lượng lần hai; vẫn truy được lần truyền lại và kết quả đã áp dụng |
| NT-06 | Bản ghi đã lấy đến sau bản ghi bàn giao hợp lệ | Không hạ trạng thái hiện tại chỉ vì đến muộn; giữ lịch sử và kiểm tra mâu thuẫn nội dung |
| NT-07 | RO-103 có C-901 và C-903 thay vì C-902 | Không coi dòng C đủ; xác định rõ sê-ri sai và phần cần thay thế |
| NT-08 | Quét RO-101 vào ngăn của một đơn khác | Không tăng lượng cho đơn khác và không mất dấu RO-101; có hướng xử lý đích sai |
| NT-09 | Thiết bị cũ gửi xác nhận sau khi nhiệm vụ đã bị thu hồi | Không tự cộng thêm; có cảnh báo/xử lý xung đột theo phiên bản và hàng thực tế |
| NT-10 | Nhận B1 lấy bù tốt cho ngoại lệ đã tạo | Dòng B đạt 8, không thành 9; lịch sử vẫn thể hiện một chiếc hỏng bị từ chối |
| NT-11 | Người không có quyền yêu cầu xuất trước A12, B7, C2 | Không bỏ chặn xuất đủ; yêu cầu được chuyển đến đúng thẩm quyền |
| NT-12 | Xuất một phần được duyệt | Nội dung kiện, phần còn lại và số tiền phải thu có phạm vi rõ; không ghi đơn đã hoàn tất toàn bộ |
| NT-13 | Thay đổi lượng sau khi đã chốt tập kết | Phải mở lại/đảo chốt có kiểm soát hoặc theo quy trình tương đương; không âm thầm giữ chốt cũ |
| NT-14 | Tổng số chiếc bằng 22 nhưng A13, B7, C2 | Không đạt điều kiện đủ đơn vì sai từng dòng và có A thừa, B thiếu |

Khi thực hiện kiểm thử, không chỉ nhìn nhãn “thành công”. Cần đối chiếu lượng theo dòng, vị trí hàng thực, lịch sử sự kiện và quyền của người thực hiện. Đặc biệt, NT-05 cần kiểm cả việc gửi lại qua mạng lẫn thao tác quét lại ngoài hiện trường; hai tình huống có thể có cách nhận diện khác nhau nhưng đều không được tạo hàng ảo.

## 13. Đo hiệu quả mà không che giấu sai lệch

Chỉ đo thời gian lấy bình quân có thể khuyến khích người lấy bấm xong trước khi bàn giao. Chỉ đo thời gian đủ đơn có thể khiến người phụ trách muốn chấp nhận cả hàng chưa kiểm. Cần đặt tốc độ cạnh chất lượng và khả năng truy vết.

| Chỉ số | Cách đọc phù hợp | Nguy cơ nếu đọc tách rời |
|---|---|---|
| Thời gian từ phát hành đến nhận phần đầu | Cho biết hàng bắt đầu về sớm hay muộn | Phần đầu về nhanh nhưng phần cuối rất chậm vẫn làm đơn trễ |
| Thời gian từ phát hành đến đủ điều kiện chốt | Đo kết quả toàn đơn sau kiểm tra | Bị làm đẹp nếu chốt khi còn ngoại lệ chưa giải quyết |
| Thời gian chờ giữa phần đầu và phần cuối được chấp nhận | Phản ánh mất cân bằng và chiếm chỗ tập kết | Không nói được nguyên nhân nếu thiếu mã ngoại lệ |
| Tỷ lệ phải lấy bù sau tiếp nhận | Gợi ý chất lượng lấy, nguồn và bảo quản | Không nên quy mọi trường hợp cho người lấy khi hỏng có thể xảy ra trên đường nội bộ |
| Tỷ lệ nhận sai đích hoặc không truy được phần | Đo tính an toàn của quá trình hợp đơn | Bỏ sót nếu nhân viên sửa bằng cách chuyển rổ không ghi nhận |
| Số rổ/đơn và lượng việc tại điểm tập kết | Hỗ trợ cân bằng tải và bố trí ngăn | Chia càng nhỏ có thể làm tăng số bàn giao hơn năng lực tiếp nhận |

Trong DH-481, phần tốt đầu tiên về lúc 09:07 và đủ điều kiện chốt sau lần nhận 09:20, tức khoảng chờ giữa hai mốc là 13 phút. Không được kết luận toàn bộ 13 phút là lỗi của một người: trong đó có vận chuyển nội bộ, kiểm tra hỏng và lấy bù. Muốn cải tiến phải tách được các đoạn và nguyên nhân có bằng chứng.

Nếu tăng từ ba lên năm người mà thời gian đủ đơn không giảm, cần xem điểm nghẽn tập kết, thời gian chuyển rổ và chờ nguồn. Không tiếp tục tăng số người chỉ dựa vào cảm giác “nhiều người thì nhanh hơn”.

## 14. Câu hỏi khảo sát cần đem ra hiện trường

Khi đi cùng người lấy và người tập kết, nên yêu cầu họ chỉ trực tiếp các bước bằng một đơn thật trong phạm vi được phép, thay vì chỉ mô tả quy trình lý tưởng.

- Một người nhận nhiệm vụ bằng mã nào? Làm sao họ biết phần lượng không thuộc người khác?
- Trong một ca có bao nhiêu rổ giống nhau, và rổ được gắn đơn ở thời điểm nào?
- Khi rổ về nhưng người nhận đang bận, ai giữ trách nhiệm? Có được đặt tạm không và nhận diện thế nào?
- Màn hình “đã xong” hiện nay nghĩa là lấy xong, giao xong hay đã kiểm đủ?
- Người tập kết biết phần cuối đang ở đâu bằng bằng chứng gì?
- Nếu thiếu một chiếc, có ai có thể tự sửa lượng để đóng đơn không? Dấu vết nằm ở đâu?
- Một người mất mạng thì ai có quyền giao lại phần việc, và xác nhận dừng như thế nào?
- Quét nhầm sang đơn khác đã từng được sửa ra sao? Có giữ được lịch sử trước sửa không?
- Hàng hỏng hoặc thừa đang nằm ở đâu trong lúc chờ quyết định?
- Đơn xuất trước một phần thì ai duyệt lượng, ai xác nhận tiền thu và ai theo dõi phần còn lại?

Kết quả khảo sát cần biến thành quy tắc có phạm vi: áp dụng cho loại đơn nào, tại điểm kiểm soát nào, bằng chứng nào làm căn cứ và ai có quyền ngoại lệ. Không sao chép một cách làm của ca ngày thành quy định toàn kho nếu ca đêm không có cùng vai trò hoặc thiết bị.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cả ba người bấm hoàn thành nên mở đóng gói | Nhầm tiến độ lấy với bằng chứng nhận; RO-102 còn đi đường nhưng đơn đã bị coi đủ | Chỉ cộng lượng tốt khi có tiếp nhận đúng đích; hiển thị riêng đã lấy, đã nhận tốt và còn thiếu |
| Giao mỗi người cùng danh sách A12/B8 rồi yêu cầu tự chia | Phạm vi quyền lấy không rõ, dễ lấy chồng và không truy được trách nhiệm | Tạo phân bổ A8/B3 và A4/B5 có nguồn, mã nhiệm vụ, người nhận và phiên bản riêng |
| Quét lại RO-101 thì cộng thêm A8/B3 | Dùng số lượt quét thay số lượng; hàng ảo che lượng thiếu của phần khác | Nhận diện cùng xác nhận để trả kết quả cũ; sự kiện khác mã nhưng cùng phân bổ vẫn phải kiểm xung đột |
| Chấp nhận cả B1 hỏng hoặc đổi nhu cầu B8 thành B9 khi lấy bù | Trộn lượng di chuyển với lượng đáp ứng; làm sai nhu cầu và có thể đưa hàng hỏng vào kiện | Ghi B4 tốt/B1 từ chối, tách chiếc hỏng, mở NV-04 thay thế liên kết ngoại lệ; giữ nhu cầu B8 |
| Đổi người ngay khi thiết bị cũ mất mạng | Không thấy tiến độ không chứng minh người cũ chưa lấy; hai người có thể cùng thực hiện | Xác minh hiện trường, thu hồi có hiệu lực hoặc cô lập quyền cũ theo phê duyệt; giữ chốt khi chưa đối chiếu lượng xung đột |
| Chỉ kiểm mã rổ, bỏ qua ngăn và phiên bản đích | Rổ đúng nhưng vào đơn khác hoặc ngăn đã đổi; hàng vật lý và dữ liệu tách rời | Đối chiếu rổ–đơn–phạm vi–ngăn tại bàn giao; chuyển đích có xác nhận và lưu lịch sử |
| Xuất 21/22 chiếc rồi tự nhân COD cũ với 21/22 | Số chiếc không đại diện giá trị; phí và khuyến mại chưa được phân bổ hợp lệ | Giữ riêng quyết định xuất một phần và quyết định số phải thu; chỉ gửi COD theo phạm vi đã được người có quyền xác nhận |

## Bài thực hành

Các bài độc lập, không cộng dồn kết quả. Mọi số lượng là chiếc; chỉ hàng tốt đã được tiếp nhận hợp lệ mới tính đáp ứng.

### 1. Phát hiện trạng thái đủ giả

**Đầu vào:** đơn DH-481/V1 yêu cầu xuất đủ A12, B8, C2 tại TK-18. NV-01 lấy A8/B3 bằng RO-101; NV-02 lấy A4/B5 bằng RO-102; NV-03 lấy C2 bằng RO-103. Tại 09:10 cả ba nhiệm vụ hiển thị “hoàn thành”, tổng đã lấy 22. Chỉ RO-101 và RO-103 đã có xác nhận nhận tốt đúng dòng tại TK-18; không có ngoại lệ khác.

**Đầu ra cần nộp:** bảng lượng tốt đã nhận và còn thiếu theo từng dòng; quyết định có cho đóng gói đủ đơn không và bằng chứng còn thiếu; danh sách lượng/trạng thái cần hiển thị để tránh hiểu nhầm “hoàn thành”.

### 2. Quét lại và lấy bù

**Đầu vào:** đơn DH-481/V1 cần A12, B8, C2. Ba rổ ban đầu đã nhận vật lý 22 chiếc; lượng tốt đang được chấp nhận là A12, B7, C2, còn B1 hỏng giữ riêng. RO-101 có A8/B3 đã được nhận với sự kiện GN-101. Thiết bị gửi lại nguyên vẹn GN-101, sau đó NV-04 đưa về B1 tốt thay thế cho chiếc hỏng và được tiếp nhận đúng.

**Đầu ra cần nộp:** lượng tốt ngay sau gửi lại; lượng tốt theo dòng, tổng tốt và tổng nhận vật lý sau lấy bù; giải thích vì sao không đổi nhu cầu B thành 9 và phải lưu liên kết nào để đối chiếu.

### 3. Hai người cùng có thể lấy một phần

**Đầu vào:** nhiệm vụ NV-02/V1 giao Bình lấy A4/B5 từ nguồn K2, đưa về TK-18 cho một đơn yêu cầu xuất đủ. Bình mất mạng sau khi tải nhiệm vụ. Chưa có bản ghi nhận hàng tại tập kết, chưa xác minh Bình đã lấy bao nhiêu hoặc đã dừng chưa. Điều phối muốn giao toàn bộ A4/B5 cho Dũng bằng nhiệm vụ mới.

**Đầu ra cần nộp:** quy trình quyết định giao lại an toàn, bằng chứng cần thu và cách xử lý khi Bình kết nối lại; ít nhất hai điều kiện phải chặn chốt đơn. Không giả định mất mạng đồng nghĩa chưa lấy hàng.

### 4. Thiết kế phạm vi xuất một phần và COD

**Đầu vào:** đơn yêu cầu xuất đủ A12/B8/C2, kho đã nhận tốt A12/B7/C2 và B1 hỏng đang giữ riêng; chưa có hàng lấy bù, chưa tạo kiện hoặc vận đơn. Đơn có COD, nhưng chưa cung cấp giá từng mặt hàng, phí, khuyến mại, quy tắc phân bổ tiền hoặc phê duyệt xuất một phần. Người phụ trách đề nghị xuất 21 chiếc tốt trước và dùng COD cũ nhân 21/22.

**Đầu ra cần nộp:** bộ điều kiện phê duyệt trước khi xuất; bảng liên kết phạm vi hàng thực xuất, phần B1 còn lại, kiện/vận đơn và khoản phải thu; quyết định có tính được COD mới từ dữ kiện này hay không. Viết hai tiêu chí nghiệm thu ngắn để chặn tự động đóng đủ đơn và tự giảm COD theo số chiếc.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

### 1. Phát hiện trạng thái đủ giả

| Dòng | Nhu cầu | Tốt đã chấp nhận | Còn thiếu |
|---|---:|---:|---:|
| A | 12 | 8 | 4 |
| B | 8 | 3 | 5 |
| C | 2 | 2 | 0 |

Chưa thể đóng gói đủ: thiếu tiếp nhận A4/B5 từ RO-102. Cần phân biệt đã lấy, đã giao, đã nhận tốt và còn thiếu, kèm nhiệm vụ/vật chứa đang giữ phần đó. Tổng tốt đã nhận là 13, dù tổng đã lấy là 22; vì vậy không suy ra đủ từ tiến độ nhiệm vụ. Không tự kết luận RO-102 bị mất chỉ vì chưa về.

### 2. Quét lại và lấy bù

Gửi lại GN-101 không đổi A12/B7/C2 vì vẫn là cùng một xác nhận đã áp dụng. Sau nhận NV-04: A12/B8/C2, tổng tốt 22; đã nhận vật lý 23, gồm một chiếc B hỏng bị từ chối. Lấy bù giải quyết lượng chưa đáp ứng, không tạo thêm nhu cầu khách. Giữ liên kết NV-04 → ngoại lệ B1 → phần bị từ chối của NV-02 để giải thích `23 = 22 + 1`, không sửa nhu cầu B8 thành B9 để che sai khác.

### 3. Hai người cùng có thể lấy một phần

Trước hết xác minh Bình đang ở đâu, đã lấy lượng nào, trong vật chứa nào, có thể xác nhận dừng và bàn giao cho ai. Đối chiếu hàng thực tế với phần phân bổ; thu hồi/cập nhật quyền cũ có hiệu lực rồi chỉ giao cho Dũng lượng còn chưa thực hiện. Nếu buộc giao lại khi chưa rõ, phải có phê duyệt ngoại lệ và cô lập phần trùng tiềm năng, không coi đây là phân công bình thường đã an toàn.

Khi Bình nối mạng, giữ bản ghi cùng phiên bản và đối chiếu quyết định thu hồi cùng hàng thực tế trước khi chấp nhận; không cộng tự động mọi xác nhận. Phải chặn chốt khi còn lượng chưa xác minh và khi có lượng vượt hoặc hai xác nhận xung đột cho cùng phân bổ. Các chặn này cần thiết vì đổi tên người nhận không tự thu hồi được thao tác trên thiết bị đang mất mạng.

### 4. Thiết kế phạm vi xuất một phần và COD

Chưa được xuất theo quy tắc xuất đủ hiện tại. Cần người có quyền duyệt xuất một phần, chốt A12/B7/C2 thực xuất và quyết định B1 chờ, hủy hay thực hiện tiếp; có đầu mối thông báo cam kết phần thiếu. Các bản ghi phải liên kết như sau:

| Thành phần | Kết quả cần được xác nhận |
|---|---|
| Phạm vi xuất lần này | A12/B7/C2 tốt, liên kết quyết định phê duyệt; không chứa B1 hỏng |
| Phần còn lại | B1 có trạng thái, người phụ trách và liên kết lượt thực hiện tiếp hoặc quyết định hủy được phép |
| Kiện và vận đơn | Nội dung thực tế của từng kiện đối chiếu về phạm vi xuất; liên kết dịch vụ vận chuyển theo mô hình kho, không mặc định một đơn một kiện |
| Khoản phải thu | Số được duyệt cho phạm vi giao, căn cứ giá/phí/khuyến mại và bên xác nhận; hiện chưa đủ dữ kiện để điền con số |

Không tính được COD mới và không có căn cứ dùng 21/22: số chiếc không biểu thị tỷ lệ giá trị. Hai tiêu chí gợi ý: (a) khi chưa có phê duyệt xuất một phần và còn thiếu B1, hệ thống giữ chặn xuất đủ, không đánh dấu đơn hoàn tất; (b) khi nhập phương án 21 chiếc mà chưa có số phải thu được duyệt, không tự sinh COD theo 21/22 và phải hiển thị bước chờ xác nhận tiền. Đánh dấu quyết định chưa có thay vì bịa số tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nhiệm vụ đã bàn giao vẫn có thể chưa đáp ứng đủ lượng đã giao lấy?
2. Mã rổ khác mã kiện ở điểm nào khi một rổ được tái sử dụng?
3. Hai lần quét cùng SKU có luôn là quét trùng không? Cần đối chiếu phạm vi nào?
4. Vì sao không chỉ giữ nhãn trạng thái “cao hơn” và bỏ mọi bản ghi đến muộn?
5. Khi ngăn tập kết thay đổi, tại sao sửa đích trên màn hình điều phối chưa đủ?
6. Khách chỉ nhận một kiện ở lần giao đầu có chứng minh người lấy thiếu hàng không? Cần nối những bằng chứng nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Bàn giao chứng minh phần hàng đã đến người nhận, không chứng minh toàn bộ đều đạt. Ví dụ B5 đã giao nhưng B1 hỏng thì chỉ B4 được chấp nhận; phải theo dõi lượng tốt và lượng từ chối riêng.
2. Rổ là vật chứa phục vụ vận hành lấy/tập kết, còn kiện có nội dung đóng gói được xác nhận để vận chuyển. Khi rổ dùng cho đơn mới, vẫn phải giữ liên kết lịch sử của lần dùng cũ; không lấy mã rổ làm bằng chứng khách đã nhận kiện.
3. Không. Hai chiếc cùng SKU có thể là hai thao tác hợp lệ; gửi lại cùng sự kiện mới là một dạng trùng. Cần đối chiếu định danh thao tác, dòng, phân bổ, lượng được phép và nội dung đã áp dụng để vừa chống cộng đôi vừa không chặn hàng thật.
4. Thời điểm nhận thông tin khác thời điểm thao tác. Bản ghi đến muộn có thể bổ sung bằng chứng sai lượng hoặc sai sê-ri; phải lưu và đối chiếu, mở ngoại lệ khi mâu thuẫn, dù không hạ trạng thái một cách máy móc.
5. Rổ đang đi đường và thiết bị mất mạng có thể vẫn theo đích cũ. Cần giữ vị trí cũ an toàn hoặc chuyển đích có xác nhận, chỉ dẫn lại người giữ rổ và kiểm đúng phạm vi lúc nhận để tránh lẫn đơn.
6. Không, đây có thể là giao một phần sau khi kho đã xuất đủ. Cần nối phần lấy được chấp nhận, nội dung kiện, bàn giao vận chuyển, lần giao và bằng chứng giao hàng và bảng kê COD; đối chiếu từng ranh giới mới xác định được điểm thiếu hoặc lệch tiền.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu tổng phân bổ còn hiệu lực của từng dòng với nhu cầu, không giao chồng cùng phần nguồn.
- [ ] Kiểm tra mỗi nhiệm vụ có người nhận, phiên bản, vật chứa và đích tập kết cụ thể.
- [ ] Thử nhận đúng rổ vào sai ngăn; xác minh không tăng lượng cho đơn sai và còn truy được vị trí rổ.
- [ ] Đối chiếu lượng đã lấy, đã giao, nhận tốt, từ chối và còn thiếu; không dùng tổng chiếc thay điều kiện từng dòng.
- [ ] Thử hàng hỏng hoặc sai sê-ri; xác minh phần đó không được tính đáp ứng và có nơi giữ ngoại lệ.
- [ ] Gửi lại cùng xác nhận nhận hàng; xác minh lượng không cộng đôi và vẫn có dấu vết lần truyền lại.
- [ ] Gửi bản ghi đến muộn hoặc nội dung mâu thuẫn; xác minh không lùi trạng thái máy móc và có xử lý xung đột.
- [ ] Thử giao lại khi thiết bị cũ mất mạng; xác minh quyền cũ và hàng ngoài hiện trường được đối chiếu trước chốt.
- [ ] Kiểm tra lấy bù liên kết phần từ chối, giữ nguyên nhu cầu và giải thích được lượng vật lý vượt lượng tốt.
- [ ] Thử xuất một phần; xác minh có phê duyệt, phần còn lại được theo dõi và COD không tự giảm theo tỷ lệ số chiếc.
- [ ] Đối chiếu nội dung được chốt với từng kiện, rồi truy được bàn giao vận chuyển và lần giao mà không suy ra bằng chứng giao thành công từ tập kết đủ.

## Kết luận

Chia một đơn cho nhiều người lấy chỉ an toàn khi từng phần có ranh giới rõ, từng vật chứa có đích rõ và điểm tập kết có quyền xác nhận theo bằng chứng. Tốc độ lấy của mỗi người không thay thế được việc đối chiếu đủ từng dòng, đúng lô hoặc sê-ri và đúng tình trạng hàng.

Khi có quét trùng, cập nhật đến muộn, mất kết nối hoặc lấy bù, phải giữ được cả lịch sử xảy ra lẫn kết quả hiện tại có hiệu lực. Kết quả tập kết sau đó nối sang nội dung kiện, vận đơn, lần giao và COD theo đúng phạm vi của từng công đoạn. Nhờ vậy, khi có thiếu hàng hoặc lệch tiền, các bên có thể lần theo từng lần bàn giao thay vì đoán trách nhiệm từ một trạng thái “đã xong”.

## Tài liệu tham khảo

Các nguồn sau mô tả cơ chế trong từng sản phẩm WMS, không phải quy tắc bắt buộc cho mọi kho. Dùng để đối chiếu cách chia việc, kiểm soát vật chứa và hợp hàng; các mã, số lượng và chính sách DH-481 trong bài vẫn là giả định riêng.

1. [Microsoft Learn — Work split](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/work-split). Tra cứu cách tách một công việc lớn cho nhiều người, bảo toàn liên kết đơn và chặn thao tác đồng thời trong phiên chia việc.
2. [Oracle Warehouse Management User's Guide — Shipping, Describing Staging and Consolidation](https://docs.oracle.com/cd/E26401_01/doc.122/e48830/T211976T430470.htm). Tra cứu tập kết khi nhiều người cùng lấy một đơn, hợp các vật chứa LPN và phân biệt tập kết với xác nhận xuất vận chuyển.
3. [SAP EWM Documentation — Consolidation Group](https://help.sap.com/saphelp_ewm900/helpdata/en/40/1e8e988ba14d14933e46385a3ccb46/content.htm?no_cache=true). Tra cứu nhóm hợp hàng quyết định những dòng nào được phép lấy/đóng chung trong HU và kiểm soát khi chuyển đóng gói.
