# Đối soát tiền thu hộ từ đối tác giao hàng theo từng kỳ

> **Trọng tâm bài học:** Đối soát COD theo kỳ phải nối phạm vi hàng thực giao, chứng từ thu, bảng kê đối tác và tiền ngân hàng ở mức từng nghĩa vụ. **Nguyên tắc cốt lõi:** Không coi giao thành công, xác nhận bảng kê và nhận đủ tiền là cùng một trạng thái; mọi khoản lệch hoặc điều chỉnh đều phải giữ bằng chứng, người chịu trách nhiệm và liên kết với kỳ gốc.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và nghĩa vụ COD để chọn đúng đơn vị đối soát.
- Thiết kế quy tắc chọn kỳ, mốc chốt và luồng bổ sung cho dữ liệu giao nhận đồng bộ muộn.
- Tính số phải chuyển, tiền đã phân bổ và số còn mở từ bảng kê COD, phí được duyệt và giao dịch ngân hàng.
- Xác định quy tắc xử lý quét trùng, thông điệp sai thứ tự, giao một phần và chênh lệch thu/chuyển trả.
- Viết tiêu chí nghiệm thu kiểm chứng được cho khóa kỳ, phân bổ tiền và bàn giao hồ sơ chênh lệch.

Đối tác báo đã thu đủ tiền chưa có nghĩa là doanh nghiệp đã nhận đủ tiền. Một vận đơn báo giao thành công cũng chưa đủ để đưa toàn bộ COD của đơn hàng vào bảng phải chuyển. Đối soát theo kỳ phải nối được ba lớp bằng chứng: hàng đã giao và số tiền cần thu; tiền đối tác xác nhận đã thu; tiền thực tế đã về đúng tài khoản và được phân bổ đúng nghĩa vụ.

Bài học tập trung vào phân tích nghiệp vụ logistics khi doanh nghiệp thuê đối tác giao hàng, thu hộ rồi chuyển tiền định kỳ. Các mốc giờ, mã và số tiền dưới đây là tình huống minh họa tự chứa; chính sách chốt kỳ, bù trừ phí và xử lý tiền về muộn cần được hai bên thống nhất, không được coi là quy định chung cho mọi đối tác.

## 1. Xác định đúng đối tượng phải đối soát

### 1.1. Các đối tượng không thể thay thế cho nhau

| Đối tượng | Ý nghĩa trong vận hành | Vai trò trong đối soát COD |
|---|---|---|
| Đơn hàng | Cam kết bán hàng với người mua, có thể gồm nhiều dòng hàng | Cung cấp giá trị hàng và phạm vi được giao, không mặc nhiên là đơn vị đối soát |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét mã và bàn giao | Chứng minh hàng nào đã đi qua từng điểm, tránh tính tiền lặp khi một vận đơn có nhiều kiện |
| Vận đơn | Hồ sơ vận chuyển thuộc một dịch vụ/đối tác, liên kết với một hay nhiều kiện theo mô hình đã thống nhất | Thường là khóa tra cứu trên bảng kê đối tác; phải gắn với đối tác và tài khoản hợp đồng |
| Lần giao | Một lần nhân viên giao hàng tiếp cận người nhận để thực hiện giao | Giúp xác định lần nào thực sự giao, thu tiền, thất bại hoặc giao một phần |
| Nghĩa vụ COD | Khoản phải thu và chuyển trả phát sinh từ một kết quả giao được công nhận | Là đơn vị tiền cần đối soát, có thể nhỏ hơn COD toàn đơn |
| Kỳ đối soát | Tập nghĩa vụ và điều chỉnh được chọn theo quy tắc chốt | Giới hạn phạm vi xác nhận giữa doanh nghiệp và đối tác |
| Khoản chuyển tiền | Tiền ghi Có thực tế trên tài khoản nhận | Có thể thanh toán nhiều nghĩa vụ, nhiều đợt hoặc nhiều kỳ |

Ví dụ, đơn DH-03 có COD 1.400.000 đồng, tách thành hai phần hàng. Chính sách cho phép giao một phần, mỗi phần được xác định COD 700.000 đồng. Chỉ phần thứ nhất đã giao và có bằng chứng thu 700.000 đồng thì kỳ hiện tại ghi nhận 700.000 đồng. Không lấy toàn bộ 1.400.000 đồng chỉ vì đơn được gắn nhãn “đã giao một phần”. Cũng không suy ra một nửa tiền chỉ từ việc giao một trong hai kiện nếu hai kiện không có giá trị thu hộ bằng nhau.

### 1.2. Bốn câu hỏi tách biệt

1. **Phải thu người nhận bao nhiêu?** Dựa trên chỉ thị COD có hiệu lực và phạm vi hàng thực giao.
2. **Đối tác đã thu bao nhiêu?** Dựa trên kết quả giao, bằng chứng giao hàng và chứng từ thu được chấp nhận.
3. **Đối tác đến hạn phải chuyển bao nhiêu?** Dựa trên nghĩa vụ đã xác nhận, số dư chuyển sang và các khoản điều chỉnh, bù trừ được phép.
4. **Doanh nghiệp đã nhận bao nhiêu?** Dựa trên giao dịch ngân hàng đã ghi Có và phân bổ được xác minh.

Nếu số tiền phải thu là 900.000 đồng nhưng chứng từ thu chỉ có 850.000 đồng, có chênh lệch thu tại lần giao. Nếu chứng từ thu đủ 900.000 đồng nhưng đối tác chỉ chuyển 850.000 đồng khi đã đến hạn, có chênh lệch chuyển trả. Hai vấn đề này cần mã nguyên nhân và đầu mối xử lý khác nhau.

## 2. Thiết kế quy tắc kỳ trước khi thiết kế bảng kê

Một nhãn như “kỳ tuần 23” chưa đủ để hai bên chọn cùng dữ liệu. BA cần làm rõ các nội dung sau với vận hành giao nhận, bộ phận đối soát và tài chính.

| Quy tắc cần thống nhất | Câu hỏi phải trả lời rõ |
|---|---|
| Phạm vi đối tác | Một kỳ thuộc pháp nhân, tài khoản hợp đồng, dịch vụ và đơn vị tiền tệ nào? |
| Mốc chọn giao dịch | Chọn theo thời điểm giao thực tế, thời điểm thu tiền, đối tác xác nhận hay hệ thống tiếp nhận? |
| Ranh giới thời gian | Múi giờ nào? Đầu kỳ có tính, cuối kỳ có tính không? |
| Thời điểm đóng dữ liệu | Dữ liệu đến sau mốc đóng được đưa vào bản bổ sung hay kỳ tiếp theo? |
| Điều kiện đủ | Có cần bằng chứng giao hàng, xác nhận thu và liên kết đúng vận đơn trước khi thành nghĩa vụ không? |
| Ngày đến hạn | Hạn chuyển tiền tính từ chốt kỳ, ngày làm việc hay lịch cụ thể theo hợp đồng? |
| Khoản bị tranh chấp | Giữ riêng dòng tranh chấp hay được phép giữ lại cả kỳ? Ai quyết định? |
| Phí và bù trừ | Khoản nào được trừ, bộ chứng từ nào bắt buộc, ai phê duyệt? |
| Tiền về sau hạn | Ghi nhận ngày ngân hàng thực tế và kỳ thanh toán nào, có đánh dấu quá hạn không? |
| Sửa kỳ đã chốt | Lập phiên bản thay thế có kiểm soát hay ghi điều chỉnh có tham chiếu ở kỳ sau? |

Nên mô tả cửa sổ kỳ dưới dạng nửa kín, chẳng hạn từ `01/06/2026 00:00:00` đến trước `08/06/2026 00:00:00`, múi giờ `Asia/Ho_Chi_Minh`. Một sự kiện đúng `08/06/2026 00:00:00` không thuộc cửa sổ này. Cách biểu diễn này tránh một sự kiện nằm trong hai kỳ liên tiếp.

Không dùng ngày nhận dữ liệu thay cho ngày xảy ra nghiệp vụ mà không ghi rõ. Khi nhân viên giao hàng mất kết nối, hai thời điểm có thể lệch nhau nhiều giờ hoặc nhiều ngày. Hệ thống cần giữ cả hai để phân biệt giao muộn với đồng bộ muộn.

### Quy tắc ví dụ cho bài học

- Kỳ K-01 chọn các nghĩa vụ COD đủ bằng chứng của lần giao thực tế trong cửa sổ nêu trên.
- Chốt ảnh dữ liệu đầu tiên lúc 18:00 ngày 08/06/2026. Dòng chưa đủ điều kiện được liệt kê trong danh sách chờ, không âm thầm bỏ mất.
- Hạn chuyển của các khoản thuộc bảng đã xác nhận là 17:00 ngày 09/06/2026.
- Tiền về được xác nhận bằng giao dịch ngân hàng đã ghi Có, không chỉ bằng ảnh lệnh chuyển của đối tác.
- Sau khi đã xác nhận bảng, dữ liệu muộn đi qua bảng bổ sung có phê duyệt và tham chiếu kỳ gốc. Ví dụ này áp dụng vào kỳ tiếp theo, không tự sửa bảng đã ký nhận.
- Phí chỉ được bù trừ khi hợp đồng cho phép và có chứng từ cùng phê duyệt tương ứng. Không có dung sai tự động xóa chênh lệch.

Các mốc trên là quy tắc giả định để giải bài, không phải lịch thanh toán mặc định của ngành logistics.

## 3. Nối bằng chứng hàng, tiền và bàn giao

### 3.1. Nguồn dữ liệu và giới hạn của từng nguồn

| Nguồn | Cung cấp bằng chứng gì? | Không tự chứng minh được gì? |
|---|---|---|
| Chỉ thị giao và lịch sử sửa COD | Số tiền cần thu, người cho phép sửa, thời điểm có hiệu lực | Hàng đã giao và tiền đã thu thực tế |
| Nhật ký quét kiện, nhận tuyến, bàn giao cho đối tác | Kiện nào đã đến tay ai, tại điểm nào | Người nhận đã nhận hàng hoặc đã trả tiền |
| Kết quả từng lần giao và POD | Phạm vi giao, thời điểm, người xác nhận, liên kết ảnh/chữ ký/chứng từ theo chính sách | Tiền đã được chuyển trả vào ngân hàng |
| Chứng từ thu và bảng kê COD của đối tác | Đối tác khai đã thu, điều chỉnh hoặc chuyển khoản nào | Tính đúng của số khai nếu thiếu đối chứng |
| Sao kê ngân hàng | Khoản tiền thực nhận, ngày ghi Có, tài khoản và mã giao dịch | Khoản đó thanh toán chính xác những vận đơn nào nếu chưa phân bổ |
| Biên bản xác nhận chênh lệch, phê duyệt bù trừ | Căn cứ chấp nhận hoặc từ chối điều chỉnh | Quyền thay đổi lịch sử giao nhận không liên quan |

POD trong bài là bằng chứng giao hàng. Có POD hợp lệ không mặc nhiên đồng nghĩa đã thu đủ COD; nội dung bằng chứng phải thể hiện hoặc liên kết được với nghĩa vụ thu tương ứng.

### 3.2. Bộ dữ liệu tối thiểu trên một dòng nghĩa vụ

Một dòng đối soát cần truy được về nguồn, thay vì chỉ có mã vận đơn và số tiền:

- Đối tác, tài khoản hợp đồng, đơn vị tiền tệ.
- Mã đơn, mã vận đơn, danh sách kiện hoặc phạm vi hàng liên quan.
- Mã lần giao được công nhận; mã sự kiện thu hoặc mã nghĩa vụ COD duy nhất.
- Thời điểm xảy ra, thời điểm nhận dữ liệu, phiên bản chỉ thị COD có hiệu lực.
- Tiền phải thu theo phạm vi giao; tiền đối tác xác nhận thu; tiền đang được chấp nhận đối soát.
- Tham chiếu POD, nhật ký quét, chứng từ thu; trạng thái kiểm tra bằng chứng.
- Kỳ nghiệp vụ gốc, kỳ hạch toán đối soát hiện tại, phiên bản bảng kê.
- Tiền đã phân bổ từ ngân hàng, bù trừ đã duyệt, phần còn phải chuyển và hạn thanh toán.
- Mã chênh lệch, người chịu trách nhiệm xử lý, hạn phản hồi, kết quả phê duyệt.

Mã vận đơn phải được xét trong phạm vi đối tác hoặc hợp đồng vì mã từ hai nguồn có thể giống nhau. Với giao một phần hoặc nhiều lần giao, chỉ khóa theo vận đơn sẽ không phân biệt được các nghĩa vụ hợp lệ khác nhau. Ngược lại, khóa theo từng lượt quét có thể tạo ra nhiều nghĩa vụ cho cùng một lần thu.

## 4. Quy trình đối soát theo kỳ

```mermaid
flowchart TD
    A["Chọn nghĩa vụ đủ điều kiện và số dư kỳ trước"] --> B["Khóa ảnh dữ liệu, lập bảng kỳ và danh sách chờ"]
    B --> C["Đối chiếu bảng đối tác ở mức dòng và tổng tiền"]
    C --> D{"Dòng khớp và đủ bằng chứng?"}
    D -->|Có| F["Xác nhận khoản chấp nhận và hạn chuyển"]
    D -->|Không| E["Mở chênh lệch, giao người xử lý và hạn phản hồi"]
    E --> G{"Đã có kết luận được duyệt?"}
    G -->|Có| F
    G -->|Chưa| H["Giữ riêng khoản tranh chấp hoặc chờ bằng chứng"]
    F --> I["Đối chiếu tiền ngân hàng và phân bổ"]
    I --> J["Chốt số dư, chuyển khoản mở và lưu phiên bản"]
    H --> J
```

Nhánh chờ bằng chứng không biến thành khoản đã thanh toán khi khóa kỳ. Quyền chốt phần không tranh chấp hoặc giữ lại khoản nào phải theo thỏa thuận đã thống nhất ở mục 2; sơ đồ không mặc định cho phép giữ tiền cả kỳ.

### Bước 1: Chuẩn bị danh sách phải đối soát

Nhận số dư chưa thanh toán từ kỳ trước bằng danh sách dòng, không chỉ một tổng tiền. Chọn các nghĩa vụ mới đủ điều kiện theo quy tắc kỳ. Tách riêng dòng thiếu POD, sai mã, chưa có chỉ thị giao một phần hoặc chưa xác định được số thực thu.

Mỗi nghĩa vụ chỉ xuất hiện một lần trong phần phát sinh gốc. Khi chuyển số dư sang kỳ sau, giữ cùng mã nghĩa vụ và số tiền còn mở. Không tạo lại nghĩa vụ thu mới cho cùng một lần giao.

### Bước 2: Nhận và chuẩn hóa bảng đối tác

Lưu tham chiếu tệp gốc, thời điểm nhận, phiên bản và người gửi theo luồng làm việc đã thống nhất. Kiểm tra tổng số dòng, tổng COD, đơn vị tiền và phạm vi tài khoản. Chuẩn hóa định dạng mã nhưng không làm mất ký tự có ý nghĩa như số 0 đầu mã vận đơn.

Một tệp đã được nhận lại không được cộng thêm vào phát sinh. Nếu đối tác gửi phiên bản sửa, hệ thống cần nhận diện phiên bản thay thế và phần thay đổi, không coi toàn bộ tệp là giao dịch mới.

### Bước 3: Khớp từng nghĩa vụ

Đối chiếu ít nhất sự tồn tại của dòng, phạm vi giao, số tiền, bằng chứng và kỳ. Chênh lệch cần có cả chiều “doanh nghiệp có, đối tác thiếu” và “đối tác có, doanh nghiệp thiếu”. Tổng tiền bằng nhau vẫn có thể do một dòng thiếu và một dòng thừa triệt tiêu nhau.

Dòng trùng mã vận đơn nhưng khác lần giao chưa chắc là trùng nghĩa vụ. Phải xem có thực sự phát sinh thu mới được cho phép hay chỉ là lần giao lại, quét lặp hoặc gửi lại thông điệp.

### Bước 4: Chốt nghĩa vụ đến hạn và bù trừ được duyệt

Tách rõ tiền COD gốc, điều chỉnh COD, phí dịch vụ và khoản bù trừ khác. Nếu phí đang tranh chấp thì không tự coi số bị trừ là khoản đã thanh toán hợp lệ. Việc có cho phép đối tác tạm giữ phần đó hay không phải theo thỏa thuận và được thể hiện riêng.

Người kiểm tra đối soát không được tự sửa chỉ thị COD hoặc bằng chứng giao hàng để làm bảng khớp. Sai dữ liệu nguồn cần được điều chỉnh qua luồng có thẩm quyền, giữ nguyên vết thay đổi.

### Bước 5: Kiểm tra tiền về và phân bổ

Khớp mã giao dịch ngân hàng, người chuyển, số tiền và nội dung chuyển với bảng thanh toán của đối tác. Một giao dịch có thể trả cho nhiều kỳ; một kỳ có thể được thanh toán bằng nhiều giao dịch. Cần bảng phân bổ liên kết hai phía thay vì ép quan hệ một-một.

Nếu đã nhận tiền nhưng chưa biết trả cho khoản nào, ghi “tiền nhận chưa phân bổ”. Không tự đánh dấu toàn bộ các kỳ của đối tác đã thanh toán và cũng không làm mất dấu tiền đã nhận.

### Bước 6: Đóng kỳ và chuyển khoản còn mở

Khóa phiên bản bảng đã xác nhận, lưu căn cứ chênh lệch, khoản đã nhận, phần còn lại và hạn xử lý. “Đã xác nhận bảng” và “đã nhận đủ tiền” là hai mốc khác nhau. Có thể hoàn thành việc lập bảng trong khi một phần nghĩa vụ vẫn còn mở hoặc quá hạn.

## 5. Công thức kiểm soát và ý nghĩa số dư

Trong một tài khoản đối tác và một đơn vị tiền, có thể dùng mô hình sau:

```text
Phải chuyển trước thanh toán
  = Số dư đầu kỳ còn phải chuyển
  + COD mới đủ điều kiện trong kỳ
  + Điều chỉnh tăng đã duyệt
  - Điều chỉnh giảm đã duyệt
  - Bù trừ hợp lệ đã duyệt

Số dư cuối kỳ còn phải chuyển
  = Phải chuyển trước thanh toán
  - Tiền ngân hàng đã phân bổ cho các nghĩa vụ trên
```

Điều chỉnh có thể liên quan kỳ cũ nhưng phải có mã riêng và tham chiếu dòng gốc. Việc chuyển số dư kỳ trước không phải điều chỉnh tăng. Tiền ngân hàng đã dùng giảm số dư kỳ trước cũng không được dùng lần nữa cho kỳ hiện tại.

Mô hình trên theo dõi khoản đối tác phải chuyển trả. Nó không thay thế đối chiếu “phải thu người nhận” với “đã thu thực tế”. Ví dụ, đối tác thu thiếu tại cửa nhưng sau đó nộp bù phần thiếu: chênh lệch ngân hàng có thể bằng 0, song sự cố thu thiếu vẫn cần được ghi nhận và kết luận đúng.

Ba kiểm soát nên luôn có:

1. Tổng phân bổ của một giao dịch ngân hàng không vượt tiền thực nhận còn có thể phân bổ.
2. Tổng nghĩa vụ chưa thanh toán ở mức dòng bằng số dư tổng của cùng phạm vi và thời điểm.
3. Số dư đầu kỳ bằng phần còn mở kỳ trước cộng/trừ các điều chỉnh chuyển tiếp có phê duyệt; mọi sai khác đều có cầu nối giải thích.

Số dư dương chưa chắc là thiếu tiền quá hạn. Phải xét hạn chuyển của từng khoản. Số dư âm có thể là trả thừa hoặc phân bổ sai; cần kiểm tra và xử lý rõ, không tự xóa về 0. Không bù chéo giữa hai đối tác, hai tài khoản hợp đồng hoặc hai đơn vị tiền nếu chưa có cơ sở nghiệp vụ được phê duyệt.

## 6. Sản phẩm mẫu: cùng một kỳ, ba lớp đối chiếu

### 6.1. Dữ liệu đã xác nhận

Áp dụng quy tắc K-01 ở mục 2. Tất cả số tiền là đồng Việt Nam. Các khoản bên dưới đã đủ bằng chứng và thuộc bảng chốt lúc 18:00 ngày 08/06/2026; hạn chuyển là 17:00 ngày 09/06/2026.

| Mã nghĩa vụ | Nguồn phát sinh | COD phải chuyển gộp | Điểm cần kiểm tra |
|---|---|---:|---|
| O-01 | Số dư kỳ trước | 1.200.000 | Chưa được trả, giữ nguyên mã gốc |
| N-01 | VĐ-01 của DH-01 | 2.400.000 | Hai kiện cùng một nghĩa vụ, không nhân đôi COD |
| N-02 | VĐ-02 của DH-02 | 1.800.000 | Hai thông điệp xác nhận cùng một sự kiện thu; chỉ tính một lần |
| N-03 | VĐ-03 của DH-03 | 700.000 | Giao một phần được duyệt; COD toàn đơn 1.400.000 đồng |
| N-04 | VĐ-04 của DH-04 | 1.500.000 | Đã xác nhận thu đủ, phải kiểm tra chuyển trả |
| N-05 | VĐ-05 của DH-05 | 1.400.000 | Không có chênh lệch thu tại cửa |
| **Tổng** | | **9.000.000** | Trong đó COD mới là 7.800.000 đồng |

Bảng đối tác khớp toàn bộ các nghĩa vụ trên. Phí dịch vụ 400.000 đồng được phép bù trừ, đã có chứng từ và phê duyệt, ghi riêng ở cấp bảng thanh toán. Không có điều chỉnh tăng hoặc giảm COD khác trong bản K-01 này.

Hai giao dịch đã ghi Có trước hạn:

| Giao dịch | Tiền thực nhận | Phân bổ đã được xác nhận |
|---|---:|---|
| R-01 | 5.000.000 | O-01: 1.200.000; N-01: 2.400.000; N-02: 1.400.000 |
| R-02 | 3.300.000 | N-02: 400.000; N-03: 700.000; N-04: 1.200.000; N-05: 1.000.000 |
| **Tổng** | **8.300.000** | Không có phần tiền nhận chưa phân bổ |

Trong bảng phân bổ công nợ, khoản bù trừ phí 400.000 đồng được áp dụng cho phần còn lại của N-05. Đây là cách tất toán công nợ bằng bù trừ đã duyệt, không phải sửa tiền người nhận đã trả của N-05 từ 1.400.000 xuống 1.000.000 đồng. Cách gắn khoản bù trừ vào dòng công nợ phải được lưu và có thể truy vết.

### 6.2. Kết quả đối soát

```text
Phải chuyển trước thanh toán = 1.200.000 + 7.800.000 - 400.000
                            = 8.600.000 đồng
Tiền thực nhận đã phân bổ    = 5.000.000 + 3.300.000
                            = 8.300.000 đồng
Số dư cuối kỳ               = 8.600.000 - 8.300.000
                            =   300.000 đồng
```

O-01, N-01, N-02 và N-03 được trả đủ bằng tiền. N-05 được tất toán bằng 1.000.000 đồng tiền nhận và 400.000 đồng bù trừ hợp lệ. N-04 còn 300.000 đồng đến hạn chưa chuyển.

Kết luận nghiệp vụ đúng là: **bảng COD đã khớp nghĩa vụ, tiền chuyển trả còn thiếu 300.000 đồng thuộc N-04**. Trước 17:00 ngày 09/06, đó là phần còn phải trả chưa đến hết hạn; sau mốc này mà chưa nhận thêm thì đánh dấu quá hạn theo quy tắc ví dụ. Không ghi chung chung “COD lệch 300.000” vì cách gọi đó không chỉ ra khâu thu hay khâu chuyển.

Không lấy 8.300.000 đồng tiền về chia theo tỷ lệ để làm mọi vận đơn trông như đã trả gần đủ. Dữ liệu phân bổ và khoản còn mở phải cho biết chính xác nghĩa vụ cần đòi tiếp.

### 6.3. Dữ liệu ngoại tuyến đến sau khi chốt

Lần giao N-06 xảy ra lúc 22:18 ngày 07/06, thu 300.000 đồng. Thiết bị mất kết nối và đến 07:30 ngày 09/06 mới gửi đủ kết quả cùng bằng chứng. N-06 không nằm trong bảng K-01 đã xác nhận ở trên.

Theo quy tắc ví dụ, lập điều chỉnh tăng J-01 trị giá 300.000 đồng để đưa vào kỳ tiếp theo, tham chiếu sự kiện N-06 và kỳ nghiệp vụ gốc K-01. Không tự sửa tổng của bản K-01 đã xác nhận. J-01 có lịch đến hạn của bảng bổ sung được chấp nhận, không bị gộp ngay vào 300.000 đồng quá hạn của N-04.

Hai khoản cùng trị giá 300.000 đồng nhưng có bản chất khác nhau:

- N-04: đã có trong bảng xác nhận và còn thiếu tiền chuyển trả.
- J-01/N-06: nghĩa vụ được xác nhận muộn do đồng bộ, cần đưa vào luồng bổ sung đúng quy tắc.

Nếu đối tác đã ghi N-06 trong bảng kê ban đầu mà doanh nghiệp chưa nhận dữ liệu, dòng đó phải hiện là “đối tác có, nội bộ chưa đủ bằng chứng” để kiểm tra, thay vì tự động loại hoặc chấp nhận bằng cách đoán theo số tiền.

### 6.4. Hồ sơ đầu ra hoàn chỉnh của K-01

Phạm vi mẫu là một tài khoản hợp đồng của một đối tác, chỉ dùng VND; không gộp tài khoản hoặc tiền tệ khác. Gói bàn giao gồm bảng nghĩa vụ ở mục 6.1, hai giao dịch và bảng phân bổ R-01/R-02, chứng từ phí được duyệt, bản K-01 đã xác nhận và hồ sơ khoản còn mở dưới đây. Các mã đều là dữ liệu minh họa, không phải giao dịch có thật.

| Thành phần đầu ra | Giá trị/kết quả phải ghi nhận |
|---|---|
| Phạm vi kỳ và phiên bản | K-01, cửa sổ ở mục 2; bản đã xác nhận với mốc dữ liệu 18:00 ngày 08/06/2026; lưu danh tính người xác nhận thực tế khi vận hành |
| Cầu nối số dư | Đầu kỳ 1.200.000 + phát sinh mới 7.800.000 − bù trừ được duyệt 400.000 − tiền phân bổ 8.300.000 = còn mở 300.000 đồng |
| Các dòng đã tất toán | O-01, N-01, N-02, N-03 bằng tiền; N-05 bằng 1.000.000 đồng tiền và 400.000 đồng bù trừ có liên kết chứng từ |
| Hồ sơ chênh lệch mở | CL-01 gắn N-04: COD đã xác nhận thu 1.500.000, tiền phân bổ 1.200.000, còn phải chuyển 300.000 đồng; không ghi là thu thiếu tại cửa |
| Bàn giao xử lý CL-01 | Chuyên viên đối soát theo dõi; tài chính xác nhận tiền về; đầu mối đối tác giải trình/chuyển phần còn lại theo luồng được ủy quyền; lưu hạn chuyển 17:00 ngày 09/06 và hạn phản hồi riêng do quy trình quy định |
| Luồng ngoài bản đã khóa | J-01/N-06 có bằng chứng thu 300.000 đồng, giữ thời điểm nghiệp vụ 07/06 và nhận dữ liệu 09/06; đưa vào kỳ tiếp theo theo mục 2, không sửa tổng K-01 |

Các quy tắc quyết định để triển khai và nghiệm thu hồ sơ này:

| Điều kiện quan sát được | Quyết định nghiệp vụ | Đầu ra kiểm chứng |
|---|---|---|
| Hai kiện N-01 cùng có quét giao, chỉ một nghĩa vụ thu hợp lệ | Giữ hai lịch sử kiện, chỉ tạo một nghĩa vụ | N-01 vẫn là 2.400.000 đồng |
| Nhận lại cùng mã sự kiện thu N-02 với nội dung không đổi | Lưu lần nhận lại, không tăng tiền | N-02 vẫn là 1.800.000 đồng; tra được cả hai lần nhận |
| Phần hàng giao của DH-03 đã được duyệt COD 700.000 đồng | Chỉ chọn phần thực giao đủ bằng chứng | N-03 là 700.000 đồng; phần chưa giao chưa thành công nợ kỳ |
| Ảnh chuyển tiền có nhưng chưa có giao dịch ghi Có | Ghi nhận thông báo của đối tác, chưa giảm nghĩa vụ bằng tiền | Không phát sinh phân bổ ngân hàng từ riêng ảnh chuyển |
| Phí có điều khoản cho phép, chứng từ và phê duyệt | Ghi cấu phần bù trừ riêng, giữ nguyên tiền thu khách | N-05 tất toán bằng hai cấu phần, COD thu vẫn 1.400.000 đồng |
| N-06 đủ bằng chứng sau khi K-01 đã xác nhận | Lập J-01 tham chiếu N-06 và K-01, áp dụng kỳ sau | Bản K-01 tái lập được tổng cũ; không trộn J-01 vào CL-01 |
| Sự kiện thất bại cũ đến sau kết quả giao hợp lệ | Xét lần giao và thời điểm nghiệp vụ; không ghi đè theo giờ nhận | Giữ nghĩa vụ đúng; nếu bằng chứng mâu thuẫn thì mở xác minh |

Ba tiêu chí Given–When–Then chốt luồng đầu-cuối:

1. **Given** K-01 có các khoản ở mục 6.1 và phí đã duyệt, **When** xác nhận hai khoản ghi Có và phân bổ R-01/R-02, **Then** phải chuyển 8.600.000 đồng, đã nhận 8.300.000 đồng, chỉ N-04 còn mở 300.000 đồng.
2. **Given** N-04 còn mở và hạn chuyển đã lưu, **When** thời điểm kiểm tra vượt 17:00 ngày 09/06 mà chưa có tiền phân bổ bổ sung, **Then** đánh dấu phần 300.000 đồng quá hạn, không đổi trạng thái giao hoặc số đã thu của vận đơn.
3. **Given** K-01 đã xác nhận, **When** N-06 đồng bộ đầy đủ ngày 09/06, **Then** tạo luồng bổ sung J-01 có tham chiếu kỳ gốc, giữ nguyên bản K-01 và không tất toán N-04 bằng khoản này.

### 6.5. Vì sao chọn thiết kế này?

- **Khóa theo nghĩa vụ, không theo lượt quét:** một vận đơn có nhiều kiện và nhiều lần nhận thông điệp. Giữ liên kết với sự kiện thu giúp chống tính trùng mà vẫn bảo toàn lịch sử bàn giao vật lý.
- **Tách sổ phân bổ khỏi bảng COD:** quan hệ nhiều giao dịch–nhiều nghĩa vụ cho phép trả nhiều đợt hoặc trả chung nhiều kỳ; kiểm tra số tiền còn có thể phân bổ ngăn dùng lại một khoản ghi Có.
- **Giữ phiên bản chốt và điều chỉnh tham chiếu:** dữ liệu ngoại tuyến có thể đến đúng sau mốc đóng. Bảng cũ phải tái lập được, còn J-01 thể hiện nguyên nhân xác nhận muộn chứ không che khoản chuyển thiếu N-04.
- **Tách chủ sở hữu theo lớp bằng chứng:** vận hành xác minh POD, đối soát nối bảng kê, tài chính xác nhận ngân hàng. Không một bên tự sửa cả dữ kiện giao lẫn tiền để làm tổng khớp.

## 7. Ma trận xử lý chênh lệch thường gặp

| Hiện tượng | Cách kiểm tra | Xử lý nghiệp vụ cần thể hiện |
|---|---|---|
| Nội bộ có nghĩa vụ, bảng đối tác thiếu | Xem POD, lần giao, tài khoản hợp đồng và kỳ chọn | Mở chênh lệch thiếu dòng; xác nhận đối tác bỏ sót hay nội bộ chọn sai kỳ |
| Đối tác có dòng, nội bộ không có | Kiểm tra mã vận đơn, nhật ký đồng bộ, bàn giao và bằng chứng thu | Giữ dòng chờ xác minh, không tự tạo giao thành công |
| Đối tác báo giao đủ nhưng thực tế giao một phần | Đối chiếu phạm vi hàng trong POD, chỉ thị cho phép và COD phần giao | Giữ tiền tương ứng phần hợp lệ; phần còn lại chờ hoặc tranh chấp theo thỏa thuận |
| Hai kiện cùng báo COD toàn vận đơn | Kiểm tra quan hệ kiện với nghĩa vụ và sự kiện thu | Ngăn nhân đôi; không xóa lịch sử quét của kiện |
| Quét hoặc thông điệp thu bị gửi lại | So mã sự kiện nguồn, lần giao, bằng chứng và tham chiếu thu | Xử lý lặp an toàn: nhận lại cùng sự kiện không tăng tổng tiền |
| Sự kiện thất bại đến sau sự kiện giao thành công | Kiểm tra thời điểm xảy ra, lần giao và phiên bản nghiệp vụ | Không hạ trạng thái chỉ theo thứ tự nhận; chuyển kiểm tra khi mâu thuẫn |
| Đối tác trừ phí chưa duyệt | Kiểm tra điều khoản, bảng phí và phê duyệt | Ghi riêng khoản bị khấu trừ chưa chấp nhận; không giảm COD gốc |
| Có ảnh chuyển nhưng chưa có tiền ngân hàng | Đối chiếu tài khoản, mã giao dịch, trạng thái ghi Có | Giữ trạng thái “đối tác báo đã chuyển”; chưa tất toán bằng tiền |
| Tiền về đúng tổng nhưng sai nội dung kỳ | Yêu cầu bảng phân bổ qua đầu mối làm việc đã được cho phép | Giữ tiền chưa phân bổ cho đến khi xác định được phạm vi |
| Đã giao và thu, sau đó khách trả hàng | Kiểm tra thu đã thực hiện, quy trình hoàn tiền và người có nghĩa vụ hoàn | Không xóa lịch sử thu; lập nghiệp vụ hoàn/điều chỉnh có căn cứ, tránh hoàn hai lần |
| COD bị sửa sau thời điểm giao | Kiểm tra phiên bản chỉ thị, thời điểm hiệu lực và người phê duyệt | Không dùng giá trị mới để thay ngầm nghĩa vụ đã thực hiện |

Khi phát hiện bằng chứng mâu thuẫn, mục tiêu là làm rõ và bảo toàn dấu vết. Không dựng POD, sửa thời gian quét, bỏ dòng bất lợi hoặc cố ý chia khoản để né kiểm soát phê duyệt. Một bảng khớp bằng cách làm mất bằng chứng không được coi là đối soát thành công.

## 8. Trạng thái và trách nhiệm cần tách riêng

### 8.1. Ba trục trạng thái

Không dùng một nhãn “hoàn tất” cho mọi việc. Tối thiểu cần phân biệt:

- **Trạng thái vận hành:** chưa giao, giao một phần, giao đủ, giao thất bại, hoàn hàng; gắn với đơn/kiện/vận đơn/lần giao đúng đối tượng.
- **Trạng thái đối soát nghĩa vụ:** chờ bằng chứng, đủ điều kiện, đang so khớp, chênh lệch, đã xác nhận, đã điều chỉnh bằng chứng hợp lệ.
- **Trạng thái thanh toán:** chưa đến hạn, đã trả một phần, đã trả đủ, quá hạn, nhận thừa hoặc tiền chưa phân bổ.

Một vận đơn giao thành công có thể đang chờ bằng chứng thu. Một bảng đã xác nhận có thể chưa thanh toán. Một khoản ngân hàng đã về có thể chưa phân bổ. Các tổ hợp này cần hiển thị được thay vì cưỡng ép sang cùng một trạng thái.

### 8.2. Quyền và trách nhiệm theo khâu

| Vai trò | Trách nhiệm chính | Giới hạn cần giữ |
|---|---|---|
| Vận hành giao nhận | Xác minh lần giao, phạm vi hàng và POD | Không tự xác nhận tiền ngân hàng đã về |
| Đầu mối đối tác | Giải trình bảng kê, chứng từ thu, lịch chuyển và phân bổ | Không tự phê duyệt yêu cầu điều chỉnh của chính mình |
| Chuyên viên đối soát | So khớp, phân loại chênh lệch, đề xuất điều chỉnh | Không xóa bằng chứng hoặc sửa COD nguồn để ép khớp |
| Tài chính/ngân quỹ | Xác nhận giao dịch ngân hàng và tiền nhận | Không tự suy diễn hàng đã giao khi thiếu bằng chứng |
| Người có thẩm quyền phê duyệt | Duyệt bù trừ, điều chỉnh hoặc kết luận tranh chấp theo hạn mức | Phải để lại căn cứ, thời điểm và phạm vi phê duyệt |

Lúc bàn giao xử lý, hồ sơ cần có mã chênh lệch, nghĩa vụ liên quan, số tiền, bằng chứng còn thiếu, người nhận việc và hạn phản hồi. Chuyển một ảnh chụp bảng tổng mà không chỉ ra dòng cần xử lý sẽ làm khoản tiền kéo dài qua nhiều kỳ mà không có chủ sở hữu.

## 9. Tiêu chí nghiệm thu nghiệp vụ

Các tiêu chí dưới đây mô tả kết quả cần quan sát, không chỉ kiểm tra một nút bấm hoặc một màn hình.

### 9.1. Chọn kỳ và khóa bảng

- Khi một sự kiện hợp lệ xảy ra đúng đầu cửa sổ, hệ thống chọn vào kỳ hiện tại; khi xảy ra đúng đầu cửa sổ kế tiếp, hệ thống chọn vào kỳ kế tiếp.
- Mỗi bảng đã xác nhận có phạm vi tài khoản, mốc dữ liệu, phiên bản, người xác nhận và tổng tiền có thể tái lập từ các dòng đã khóa.
- Dòng đủ điều kiện đến sau chốt được đưa vào danh sách bổ sung có tham chiếu kỳ gốc, không làm thay đổi ngầm bản đã xác nhận.
- Số dư mở kỳ trước được chuyển tiếp bằng mã nghĩa vụ và phần còn lại, không làm tăng doanh số thu COD mới.

### 9.2. Chống tính trùng và sai thứ tự

- Khi nhận lại cùng sự kiện thu của N-02 hai lần, tổng nghĩa vụ vẫn là 1.800.000 đồng và lịch sử tiếp nhận vẫn truy được hai lần nhận.
- Khi hai kiện của N-01 được quét giao thành công, tổng nghĩa vụ vẫn là 2.400.000 đồng nếu chỉ có một nghĩa vụ thu ở cấp vận đơn.
- Khi sự kiện giao thất bại cũ đến sau kết quả giao thành công hợp lệ, khoản COD đã xác nhận không tự bị xóa hoặc chuyển sang thất bại chỉ vì thứ tự đồng bộ.
- Khi có hai bằng chứng thực sự mâu thuẫn, hệ thống giữ trạng thái cần xác minh; không tự chọn kết quả có lợi hơn cho việc khớp tiền.

### 9.3. Giao một phần và sửa tiền

- Với DH-03, chỉ ghi 700.000 đồng cho phần giao đã duyệt. Phần chưa giao không trở thành công nợ đến hạn chỉ do đơn có COD toàn phần 1.400.000 đồng.
- Nếu không có căn cứ phân bổ COD cho phần hàng thực giao, dòng được đánh dấu thiếu điều kiện thay vì tự chia đều theo số kiện.
- Một sửa đổi COD sau giao chỉ tác động khi qua luồng điều chỉnh được duyệt, giữ cả giá trị gốc và giá trị điều chỉnh.

### 9.4. Tiền về, phí và công nợ

- Với dữ liệu K-01, hệ thống tính phải chuyển 8.600.000 đồng, tiền nhận 8.300.000 đồng, còn mở 300.000 đồng của N-04.
- Nếu khoản phí 400.000 đồng chưa được duyệt, hệ thống không ghi là bù trừ hợp lệ. Khi các dữ kiện khác giữ nguyên, 700.000 đồng còn chưa được tất toán, trong đó 400.000 đồng phải có trạng thái xử lý riêng.
- Một giao dịch ngân hàng không được phân bổ vượt số tiền còn lại của chính giao dịch đó; mọi chỉnh phân bổ đều có dấu vết và không tạo tiền nhận mới.
- Trước hạn, phần còn mở hiển thị chưa đến hết hạn; sau hạn, phần chưa trả được phân loại quá hạn theo lịch áp dụng. Khoản chưa có hạn được báo thiếu dữ liệu, không tự coi là đúng hạn.
- Một ảnh lệnh chuyển chưa kèm khoản ghi Có không làm nghĩa vụ chuyển sang “đã trả đủ”.

## 10. Theo dõi chất lượng đối soát để cải thiện vận hành

Báo cáo cần giúp tìm đúng khâu gây vướng thay vì chỉ nêu một tỷ lệ khớp chung:

| Chỉ số | Cách hiểu nên thống nhất | Hành động vận hành có thể rút ra |
|---|---|---|
| Số dòng và giá trị thiếu bằng chứng | Tách thiếu POD, thiếu chỉ thị giao một phần, thiếu xác nhận thu | Sửa bước thu bằng chứng tại lần giao hoặc lúc bàn giao tuyến |
| Chênh lệch thu tại cửa | So tiền phải thu với tiền có chứng từ thu | Kiểm tra chỉ thị COD, thao tác giao một phần, việc xử lý thu thiếu |
| Công nợ quá hạn | Tổng phần nghĩa vụ đã đến hạn còn chưa được tất toán tại thời điểm báo cáo | Theo dõi đối tác và khoản cụ thể cần thu hồi |
| Tiền nhận chưa phân bổ | Tiền đã ghi Có nhưng chưa gắn nghĩa vụ | Làm rõ nội dung chuyển và chuẩn hóa bảng thanh toán |
| Điều chỉnh do dữ liệu đến muộn | Đếm sự kiện thực xảy ra trong kỳ cũ nhưng được xác nhận sau chốt | Kiểm tra vùng mất kết nối, quy trình kết ca và đồng bộ thiết bị |
| Tỷ lệ khớp ngay vòng đầu | Định nghĩa riêng theo số dòng và theo giá trị, ghi rõ mẫu số | Xác định lỗi mapping, sai kỳ hay chất lượng bảng kê |

Giảm tỷ lệ chênh lệch bằng cách loại bớt dòng chưa có bằng chứng khỏi báo cáo là sai mục tiêu. Những dòng đó phải nằm ở nhóm chờ xử lý với số lượng, số tiền và tuổi tồn rõ ràng.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy COD toàn đơn khi chỉ giao một phần | Nhầm đơn bán hàng với phạm vi nghĩa vụ; đòi đối tác tiền chưa thu hợp lệ | Sai: DH-03 vào kỳ 1.400.000 đồng → Đúng: N-03 chỉ 700.000 đồng theo phần được duyệt; thiếu căn cứ phân bổ thì chuyển chờ |
| Cộng lại bảng kê gửi lại hoặc mỗi lần quét kiện | Dùng lượt nhận dữ liệu làm giao dịch mới; nhân đôi tiền dù không có lần thu mới | Nhận diện tệp/phiên bản và mã sự kiện thu; gửi lại N-02 không tăng 1.800.000 đồng, nhưng vẫn lưu vết tiếp nhận |
| Thấy tổng bằng nhau liền xác nhận khớp | Bỏ kiểm tra hai chiều ở mức dòng; dòng thiếu và dòng thừa có thể triệt tiêu nhau | Đối chiếu cả nội bộ có–đối tác thiếu và chiều ngược lại; mở riêng hai hồ sơ dù cùng số tiền |
| Sửa ngày nhận tiền hoặc tự kéo dữ liệu muộn vào bản đã ký | Muốn làm đẹp kỳ hoặc dùng một ngày cho cả nghiệp vụ và đồng bộ; mất dấu quá hạn, không tái lập được bảng cũ | Giữ ngày ghi Có thực tế; dữ liệu muộn đi qua điều chỉnh có mã, tham chiếu kỳ gốc và phê duyệt |
| Trừ phí chưa duyệt vào tiền thu khách | Gộp COD với phí dịch vụ; che khấu trừ không hợp lệ và làm sai sự cố thu tại cửa | Giữ COD gốc N-05 là 1.400.000 đồng; phí chỉ được tất toán riêng khi đủ căn cứ, chưa duyệt thì để khoản mở |
| Dùng ảnh lệnh chuyển hoặc chia tiền về theo tỷ lệ để đóng mọi dòng | Nhầm thông báo chuyển với tiền ghi Có, hoặc đoán phân bổ; xóa dấu khoản đối tác còn nợ | Chỉ dùng giao dịch đã ghi Có; thiếu căn cứ phân bổ thì giữ tiền chưa phân bổ, không tự coi N-04 đã trả đủ |
| Cập nhật thất bại cũ đè giao thành công vì đến sau | Xử lý theo thứ tự nhận thay vì lần giao/thời điểm nghiệp vụ; xóa sai nghĩa vụ đã thu | Đối chiếu lần giao, thời điểm và bằng chứng; giữ sự kiện cũ trong lịch sử, chuyển xác minh nếu mâu thuẫn thực sự |

## Bài thực hành

### Đề bài

Sử dụng đúng dữ kiện K-01 ở mục 6. Không cộng N-06/J-01 vào bản K-01 đã xác nhận. Xét độc lập từng yêu cầu sau nếu không có chỉ dẫn khác:

1. Tính tổng COD mới, tổng nghĩa vụ gồm số dư, tiền phải chuyển sau phí, tiền đã nhận và số còn mở. Chỉ ra dòng chưa tất toán.
2. Đối tác gửi lại toàn bộ tệp kê N-01 đến N-05 và gửi lại sự kiện thu của N-02. Bảng đúng có tăng tiền không? Cần giữ dấu vết gì?
3. Giả sử khoản phí 400.000 đồng chưa được phê duyệt, số chưa tất toán là bao nhiêu? Có được sửa tiền đã thu của N-05 còn 1.000.000 đồng không?
4. Với bản gốc có phí đã duyệt, ngày 10/06 nhận thêm R-03 là 300.000 đồng và xác nhận trả cho N-04. Trạng thái nào thay đổi, lịch sử nào phải giữ?
5. Khi N-06 đồng bộ muộn, cần lưu những thời điểm và liên kết nào để người kiểm tra hiểu vì sao không có trong bản K-01? Vì sao không thể chỉ đưa 300.000 đồng này vào chênh lệch N-04?
6. Một bảng tổng của đối tác bằng đúng 9.000.000 đồng trước phí nhưng thiếu N-03 trị giá 700.000 đồng và có một dòng lạ 700.000 đồng. Có thể kết luận khớp không? Thiết kế hai dòng hồ sơ chênh lệch, mỗi dòng có chiều lệch, số tiền, bằng chứng cần xác minh, người xử lý và điều kiện đóng.

<details>
<summary>Đáp án gợi ý bài thực hành 1–6</summary>

1. COD mới là 7.800.000 đồng; nghĩa vụ gộp gồm số dư là 9.000.000 đồng; phải chuyển sau phí là 8.600.000 đồng; đã nhận 8.300.000 đồng; còn N-04 là 300.000 đồng. O-01 chỉ là tiền chưa được trả của kỳ trước nên cộng vào phải chuyển nhưng không tính lại vào COD mới; phí chỉ giảm nghĩa vụ thanh toán khi đã được duyệt.
2. Không tăng tiền. Lưu phiên bản/tệp nhận lại, mã sự kiện, lần nhận và kết quả nhận diện lặp. Nếu nội dung khác bản gốc thì cần luồng xử lý phiên bản hoặc mâu thuẫn, không tự bỏ qua khác biệt.
3. Chưa tất toán 700.000 đồng, gồm 300.000 đồng thiếu chuyển N-04 và 400.000 đồng khấu trừ chưa được chấp nhận. Không sửa tiền thu N-05; phí và COD là hai cấu phần khác nhau.
4. N-04 hết số dư sau khi R-03 đã ghi Có và phân bổ. Giữ ngày thực nhận 10/06 và dấu vết đã quá hạn sau 17:00 ngày 09/06; không đổi ngày nhận để làm khoản đó trông như trả đúng hạn.
5. Lưu thời điểm giao/thu 07/06, thời điểm tiếp nhận 09/06, mốc chốt bản K-01, nghĩa vụ N-06, điều chỉnh J-01, bằng chứng và bảng bổ sung. N-04 và N-06 là hai nghĩa vụ khác nhau, dù cùng số tiền; gộp chúng sẽ che mất khoản còn thiếu và có thể làm thất thoát công nợ.
6. Chưa khớp. Hồ sơ thứ nhất ghi “nội bộ có N-03, đối tác thiếu”, 700.000 đồng; đối soát phối hợp vận hành kiểm tra POD và chỉ thị giao một phần, chỉ đóng khi hai bên thống nhất bổ sung hoặc có căn cứ loại dòng theo thẩm quyền. Hồ sơ thứ hai ghi “đối tác có dòng lạ, nội bộ chưa có căn cứ”, 700.000 đồng; đầu mối đối tác cung cấp mã vận đơn/lần giao và chứng từ thu để đối soát xác minh, chỉ đóng khi liên kết được nghĩa vụ hợp lệ hoặc xác nhận loại dòng sai có lưu vết. Hai dòng không được tự bù nhau chỉ vì cùng trị giá; mỗi hồ sơ cần hạn phản hồi theo quy trình và người nhận việc cụ thể khi vận hành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một vận đơn có nhiều lần giao không đồng nghĩa với nhiều nghĩa vụ COD?
2. Trạng thái “đã xác nhận bảng kê” khác “đã nhận đủ tiền” ở bằng chứng nào?
3. Tại sao phải giữ cả thời điểm xảy ra lần giao và thời điểm nhận dữ liệu khi thiết bị mất kết nối?
4. Một sự kiện đúng đầu cửa sổ kỳ tiếp theo thuộc kỳ nào nếu quy tắc là cửa sổ nửa kín? Vì sao?
5. Tiền ngân hàng đã về đủ tổng nhưng chưa xác định trả cho nghĩa vụ nào có cho phép đóng các khoản mở không?
6. Nếu đối tác đã nộp bù đủ một khoản thu thiếu tại cửa, có được xóa hồ sơ sự cố thu thiếu không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Lần giao thất bại hoặc thông điệp gửi lại không tự tạo lần thu mới. Chỉ kết quả giao/thu đủ điều kiện và có căn cứ mới phát sinh nghĩa vụ; giao một phần nhiều đợt có thể tạo nhiều nghĩa vụ nếu được phép và phân bổ COD rõ ràng.
2. Xác nhận bảng kê chứng minh các bên đã thống nhất phạm vi và giá trị nghĩa vụ. Nhận đủ tiền cần giao dịch ngân hàng ghi Có và phân bổ cho đúng phần phải chuyển bằng tiền; ký bảng chưa chứng minh tiền đã về. Nếu nghĩa vụ được tất toán cả bằng bù trừ hợp lệ thì phải ghi riêng cấu phần đó, không gọi tiền bù trừ là tiền ngân hàng đã nhận.
3. Thời điểm xảy ra xác định kỳ nghiệp vụ theo chính sách; thời điểm tiếp nhận giải thích dữ liệu có kịp mốc chốt hay không. Gộp hai thời điểm sẽ biến lỗi đồng bộ thành giao sai kỳ hoặc sửa bảng đã khóa không có dấu vết.
4. Thuộc kỳ tiếp theo vì đầu cửa sổ được tính còn cuối cửa sổ không tính. Hai cửa sổ liền nhau vì thế không ghi nhận cùng sự kiện hai lần.
5. Không. Phải ghi tiền nhận chưa phân bổ vì tổng đúng chưa chứng minh đã trả cho dòng nào; đoán phân bổ có thể che một khoản quá hạn hoặc dùng cùng tiền nhiều lần.
6. Không xóa. Nộp bù có thể tất toán nghĩa vụ chuyển trả nhưng không thay đổi việc đã thu sai tại lần giao; hồ sơ cần kết luận nguyên nhân, số bù và liên kết chứng từ để cải thiện vận hành và tránh yêu cầu bù lần nữa.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng truy được đối tác, tài khoản hợp đồng, tiền tệ, vận đơn, lần giao và mã nghĩa vụ COD; không chỉ dựa vào mã vận đơn trần.
- [ ] Phạm vi hàng thực giao và COD được duyệt có bằng chứng; không tự chia tiền theo số kiện khi giao một phần.
- [ ] Quy tắc kỳ có mốc nghiệp vụ dùng để chọn, múi giờ, ranh giới nửa kín, mốc chốt và hạn chuyển rõ ràng.
- [ ] Cùng một sự kiện thu hoặc tệp kê gửi lại không tăng tiền; lịch sử tiếp nhận vẫn tra được.
- [ ] Sự kiện cũ đến sau không tự hạ trạng thái giao hợp lệ; bằng chứng mâu thuẫn được đưa vào luồng xác minh.
- [ ] Dữ liệu ngoại tuyến giữ cả thời điểm xảy ra và tiếp nhận; sau chốt có điều chỉnh tham chiếu, không thay ngầm bản đã xác nhận.
- [ ] Đối chiếu đủ hai chiều ở mức dòng ngay cả khi tổng hai bảng bằng nhau.
- [ ] COD gốc, phí và bù trừ có cấu phần riêng; chỉ bù trừ khi có điều khoản, chứng từ và phê duyệt hợp lệ.
- [ ] Mỗi khoản tiền dùng tất toán có giao dịch ghi Có và căn cứ phân bổ; tổng phân bổ không vượt tiền còn dùng được.
- [ ] Số dư đầu kỳ nối được các dòng mở kỳ trước; tổng cuối kỳ bằng tổng phần chưa tất toán theo dòng và cùng phạm vi.
- [ ] Trạng thái bảng đã xác nhận, tiền trả một phần/đủ và quá hạn được phân biệt theo mốc kiểm tra; tiền chưa phân bổ không tự đóng nghĩa vụ.
- [ ] Hồ sơ chênh lệch có mã, bằng chứng, người xử lý và hạn phản hồi; phiên bản bảng, ngày ghi Có và phê duyệt được bảo toàn, không dựng hoặc xóa bằng chứng để ép khớp.

## Kết luận

Đối soát COD theo kỳ cần khép kín đường đi của nghĩa vụ: từ phạm vi hàng thực giao, bằng chứng thu, bảng xác nhận đối tác đến tiền ngân hàng và phần còn mở. Chốt kỳ tốt không chỉ tạo ra một tổng tiền bằng nhau. Nó cho biết mỗi khoản phát sinh từ lần giao nào, ai đang chịu trách nhiệm, đã được thanh toán bằng gì, còn thiếu bao nhiêu và sẽ được xử lý tiếp ở đâu mà không làm mất lịch sử.

## Tài liệu tham khảo

1. [Vietnam Post – Cổng thông tin dịch vụ](https://vnpost.vn/). Tra cứu dịch vụ phát hàng thu tiền/thu hộ COD, điều kiện cung cấp và hướng dẫn liên quan; khi xác định kỳ và hạn chuyển phải dùng thỏa thuận có hiệu lực của tài khoản, không suy từ mốc giả định trong bài.
2. [Viettel Post – Cổng thông tin dịch vụ](https://viettelpost.com.vn/). Tra cứu thông tin dịch vụ thu hộ và hỗ trợ đối soát theo đối tác thực tế; dùng để lập danh sách điều khoản cần xác nhận về chứng từ, chuyển tiền và khấu trừ, không coi mọi hợp đồng có cùng lịch thanh toán.
3. [GS1 – EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis). Tra cứu mô hình sự kiện truy xuất hàng hóa và ngữ nghĩa sự kiện để nối quét mã, thời điểm nghiệp vụ và bàn giao với hồ sơ nghĩa vụ; chuẩn này không thay thế hợp đồng COD hoặc bằng chứng ngân hàng.
