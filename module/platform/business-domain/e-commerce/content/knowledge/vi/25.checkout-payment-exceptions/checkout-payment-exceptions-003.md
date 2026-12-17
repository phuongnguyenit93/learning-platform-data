# Phân tích trường hợp khách đóng trang nhưng bên thu tiền đã nhận tiền

> **Trọng tâm bài học:** Phân tích khoản thu đã xảy ra khi khách đóng trang, rồi xác định quyền tiếp tục, giao hoặc hoàn của đúng đơn và từng dòng hàng. **Nguyên tắc cốt lõi:** Đường quay về chỉ giúp xem kết quả; bằng chứng tiền độc lập và quyền hàng hiện hành mới quyết định tác động, không để một lần xem lại sinh thêm đơn, thu hoặc hoàn.

## Mục tiêu học tập

- Phân biệt việc khách rời trang, kết quả từng lần trả tiền, khoản thu đã xác minh và quyền thực hiện đơn.
- Lập bộ bằng chứng để ghi nhận đúng khoản thu khi thông báo thiếu, lặp hoặc đến sau quyết định hết hạn.
- Tính tổng thu, tiền dư, mức hoàn theo từng đơn vị và nguồn hoàn khi khách trả lại một phần đơn.
- Thiết kế quyết định tại hạn giữ sản phẩm cuối mà không vừa xác nhận giao vừa giải phóng cùng quyền hàng.
- Viết tiêu chí nghiệm thu và thông tin khách hàng dựa trên điều đã biết, không lấy trang cảm ơn làm điều kiện công nhận tiền.

## 1. Khách rời màn hình không làm biến mất một khoản thu

Khách bấm trả tiền, xác nhận tại ứng dụng ngân hàng rồi đóng trang mua hàng. Họ không thấy trang cảm ơn, còn nhân viên bán hàng thấy đơn “chờ thanh toán”. Sau đó bên cung cấp dịch vụ thanh toán có bằng chứng đã thu tiền thành công. Trong tình huống này, vấn đề nghiệp vụ không phải làm sao buộc khách quay lại trang, mà là xác định cửa hàng đã nhận được bằng chứng gì, tiền thuộc nghĩa vụ nào và cửa hàng còn quyền thực hiện phần hàng nào.

Cần tách ba sự thật:

- **Khách đã làm gì trên giao diện:** đóng tab, mất mạng, quay lại giỏ, xem thông báo lỗi hoặc chưa từng thấy kết quả.
- **Nguồn thu tiền đã thực hiện điều gì:** mới nhận yêu cầu, giữ hạn mức, đang xử lý, thu thành công hay trả lại tiền.
- **Cửa hàng được phép làm gì với đơn:** tiếp tục giữ hàng, chấp nhận thực hiện, dừng chờ đối chiếu, hủy phần chưa giao hoặc giải quyết tiền đã thu cho đơn không thể thực hiện.

Ba sự thật có thể đến hệ thống cửa hàng ở những thời điểm khác nhau. Đóng tab chỉ nói rằng một kênh hiển thị đã kết thúc. Nó không chứng minh giao dịch đã thất bại, không phải yêu cầu hủy đơn được xác nhận và cũng không phải bằng chứng cho phép cửa hàng bỏ qua tiền đã thu.

Bài này tập trung vào việc phân tích ngoại lệ **đường trả tiền đã phát sinh kết quả nhưng khách không hoàn tất đường quay về**. Không mở rộng thành hướng dẫn xây cổng thanh toán, kế toán doanh thu hoặc vận hành giao nhận. Thanh toán và vận chuyển chỉ được xét tại điểm chúng làm thay đổi nghĩa vụ tiền, quyền thực hiện đơn và quyền lợi của khách.

## 2. Làm rõ “bên thu tiền đã nhận tiền” trước khi kết luận

### 2.1. Không dùng một câu nói thay cho trạng thái có bằng chứng

Một ảnh chụp trừ tiền của khách là thông tin quan trọng để hỗ trợ, nhưng chưa đủ để tự gán khoản tiền vào một đơn cụ thể. Tương tự, thông báo “đã tiếp nhận” của bên cung cấp không nhất thiết có nghĩa đã thu thành công. BA phải hỏi chính xác trạng thái mà nguồn chịu trách nhiệm xác nhận, phạm vi khoản tiền, mã giao dịch và khả năng kết quả còn thay đổi.

| Điều quan sát được | Có thể kết luận gì? | Chưa được tự kết luận gì? |
|---|---|---|
| Khách đóng tab sau khi xác nhận | Kênh hiển thị tại tab đó không còn hoạt động | Giao dịch thất bại; đơn đã hủy; tiền sẽ tự quay lại |
| Khách thấy số dư khả dụng giảm | Có dấu hiệu liên quan đến tiền cần tra cứu | Cửa hàng đã thu đúng số tiền của đúng đơn; hay đây chỉ là giữ tiền |
| Nguồn xác nhận đã nhận yêu cầu | Có một yêu cầu đang được xử lý theo trạng thái nguồn | Đã thu xong; được giao hàng |
| Nguồn xác nhận chỉ giữ hạn mức | Có quyền thu hoặc khoản giữ theo phương thức và chính sách | Đã thu thật; cần hoàn một khoản đã thu |
| Nguồn có bằng chứng thu thành công đúng giao dịch | Có một khoản thu cần ghi nhận, đối chiếu và xử lý | Đơn tự động còn hiệu lực; mọi dòng hàng đều được giao |
| Cửa hàng chưa nhận thông báo | Kênh thông báo chưa cung cấp đủ dữ kiện | Nguồn chưa thu hoặc sẽ không thu |
| Nguồn đã thu nhưng chuyển tiền ròng về sau | Có thể đã đủ căn cứ ghi nhận khoản thu theo chính sách chấp nhận nguồn | Khách phải thanh toán lần nữa vì chưa tới kỳ chuyển tiền của nhà cung cấp |

Cách gọi và mức bảo đảm khác nhau giữa phương thức, nhà cung cấp và hợp đồng. Trong bài, **“thu thành công đã xác minh”** là một kết quả đủ thẩm quyền theo chính sách tích hợp đã chốt để ghi nhận khoản thu của đúng người bán, đúng đơn, đúng số tiền và tiền tệ. Đây là quy ước nghiệp vụ của tình huống, không phải cam kết rằng mọi rủi ro hoàn trả hoặc tranh chấp sau này đều biến mất.

### 2.2. Xác nhận tiền và xác nhận đơn là hai quyết định

Một khoản thu hợp lệ trả lời câu hỏi “đã có bao nhiêu tiền thật gắn với giao dịch này?”. Còn “đơn có thể tiếp tục không?” phải trả lời thêm:

1. Khoản thu đáp ứng đúng nghĩa vụ đã được khách chấp nhận hay chưa?
2. Đơn và phần hàng liên quan còn hiệu lực không?
3. Giữ chỗ còn hợp lệ hay sản phẩm cuối đã được khách khác giữ đúng quyền?
4. Có yêu cầu hủy hoặc dừng giao đang cần phân xử không?
5. Tổng thu có bị dư do khách trả lại bằng lần khác không?

Nếu tiền đã thu nhưng hàng không còn quyền thực hiện, cửa hàng vẫn phải ghi nhận khoản tiền. Kết luận tiếp theo có thể là không thực hiện đơn và hoàn tiền, không phải xóa khoản thu hoặc lấy lại hàng đã thuộc quyền khách khác.

## 3. Hồ sơ tình huống xuyên suốt

Cửa hàng **Nếp** bán văn phòng phẩm. Khách tạo đơn `NEP-731`, chọn trả trước toàn bộ và đóng tab ngay sau khi xác nhận ở nguồn thanh toán. Các số tiền sau đều là VND; không có thuế hoặc phụ phí khác ngoài phần đã nêu.

| Dòng | Số lượng | Giá một đơn vị trước giảm | Thành tiền trước giảm | Giảm được phân bổ | Thực trả sau giảm |
|---|---:|---:|---:|---:|---:|
| S: Sổ bìa cứng | 2 | 240.000 | 480.000 | 48.000 | 432.000, tức 216.000/quyển |
| T: Túi đựng tài liệu | 1 | 320.000 | 320.000 | 32.000 | 288.000 |
| Tiền hàng | 3 đơn vị | — | 800.000 | 80.000 | 720.000 |
| Phí giao hàng | 1 | — | 24.000 | 0 | 24.000 |
| Tổng đơn | — | — | 824.000 | 80.000 | **744.000** |

Chính sách giả định dùng riêng trong bài:

- Mã giảm 80.000 đã được chấp nhận khi tiền hàng trước giảm đạt 800.000. Giảm phân bổ theo tỷ trọng tiền hàng: S nhận 60% và T nhận 40%. Không xét lại ngưỡng giảm khi cửa hàng chấp nhận hủy hoặc trả một phần theo chính sách của đơn.
- Quyền giữ hàng có hạn đã ghi cùng đơn. Đóng trang không rút ngắn hoặc gia hạn hạn này. Cửa hàng quyết định tiếp tục đơn trên một trạng thái nhất quán giữa nhận tiền và hết hạn.
- Trước bàn giao, nếu toàn đơn được hủy hợp lệ thì hoàn cả phí giao. Nếu vẫn giao phần còn lại hoặc chỉ trả một phần sau giao, phí 24.000 không hoàn trong tình huống này.
- Chỉ cho thực hiện đơn trả trước khi tiền đã được xác minh đủ và phần hàng còn quyền thực hiện. Không dùng việc khách có ở lại trình duyệt hay không làm điều kiện.
- Nếu đơn đã hủy, giữ chỗ đã được giải phóng và sản phẩm cuối đã thuộc một đơn hợp lệ khác, tiền đến sau không tự phục hồi đơn cũ. Cửa hàng giải quyết khoản đã thu theo luồng tiền sau hủy.
- Hoàn đang xử lý chưa phải hoàn thành công. Gửi lại yêu cầu tra cứu, thông báo thu hoặc thông báo hoàn không làm tăng tiền hoặc số lượng hàng.

Các chính sách trên là dữ kiện bài tập, không phải thông lệ bắt buộc của mọi cửa hàng. Khi doanh nghiệp chọn chính sách khác, kết quả mong đợi phải thay đổi tương ứng và được thể hiện rõ trong tiêu chí nghiệm thu.

### 3.1. Các mã không được gộp

| Mã trong tình huống | Định danh cái gì? | Dùng để ngăn nhầm lẫn gì? |
|---|---|---|
| `NEP-731` | Đơn và nghĩa vụ mua đã chấp nhận | Không tạo thêm đơn chỉ vì khách trở lại |
| `TRY-A` | Lần thử trả tiền thứ nhất | Phân biệt lần thử mới với xem lại kết quả cũ |
| `COL-A` | Khoản thu thực tế của lần thử A | Một khoản thu thấy qua nhiều nguồn chỉ được cộng một lần |
| `EV-A1`, `EV-A2` | Các thông báo về khoản `COL-A` | Hai lần giao thông báo không thành hai lần khách trả |
| `TRY-B`, `COL-B` | Lần thử khác và khoản thu thứ hai nếu thực sự có | Không bỏ qua tiền thu dư chỉ vì đơn đã đủ tiền |
| `REF-EX-1` | Hồ sơ thực hiện hoàn tiền dư | Tra kết quả cũ trước khi thử lại, không tạo nghĩa vụ mới |

Mã sự kiện khác nhau không đủ để khẳng định có hai khoản thu. Ngược lại, cùng một đơn không có nghĩa chỉ có thể có một khoản thu thật. Cần có liên kết giữa yêu cầu mua, lần thử, khoản thu và từng thông báo.

## 4. Ví dụ hoàn chỉnh: ghi nhận tiền và thực hiện đơn khi khách không quay lại

Đây là **nhánh A**, độc lập với các nhánh tiền đến sau hủy hoặc thu hai lần ở phần sau. Đầu vào là toàn bộ hồ sơ Nếp ở mục 3: S2 giá ròng 432.000, T1 giá ròng 288.000, phí 24.000, tổng 744.000; chưa có thu hoặc hoàn khác. Đơn và giữ chỗ còn hiệu lực khi chốt tiếp tục. Việc khách xem lại ở A5 là tùy chọn, không phải điều kiện để A6 được diễn ra. Ký hiệu S2, S1 và T1 là loại hàng kèm số lượng, không phải mã đơn vị; một sổ trả và một sổ giữ lại là hai đơn vị khác nhau.

| Mốc | Dữ kiện mới | Cửa hàng biết và phải làm gì? | Khách hoặc nhân viên nên thấy gì? |
|---|---|---|---|
| A0 | Tạo `NEP-731`, giữ S2 và T1; nghĩa vụ 744.000 | Lưu giá, phân bổ ưu đãi, hạn và liên kết `TRY-A` | Đơn chờ kết quả trả tiền, số phải trả 744.000 |
| A1 | Khách xác nhận tại nguồn rồi đóng tab | Chưa suy kết quả từ hành vi đóng trang | Không cần buộc khách ở lại để đơn có hiệu lực |
| A2 | Nguồn thu `COL-A` thành công 744.000; cửa hàng chưa nhận đủ bằng chứng | Có khoảng trống thông tin tại cửa hàng; chờ/tra cứu theo chính sách | Nếu khách hỏi, nói đang kiểm tra, không mời thanh toán lại ngay |
| A3 | Bằng chứng đủ thẩm quyền cho `COL-A` tới cửa hàng | Xác minh liên kết, ghi thu 744.000 một lần; kiểm quyền đơn, tiền và giữ hàng | Đơn đã nhận đủ tiền, tiếp tục thực hiện nếu phần hàng còn hợp lệ |
| A4 | `EV-A2` hoặc kết quả đối chiếu nhắc lại `COL-A` | Đối chiếu về khoản đã có; không thu mới, không tạo đơn mới | Giữ kết quả đã xác minh, không phát thêm quyền giao |
| A5 | Khách mở lịch sử đơn hoặc tra cứu hợp lệ | Đọc trạng thái nghiệp vụ đã ghi nhận | Thấy cùng đơn `NEP-731`, cùng 744.000, không bị đưa về bước mua lại |
| A6 | Kho kiểm tra quyền hiện hành và bàn giao S2, T1 | Tiêu thụ đúng quyền giữ của lượng được giao; không phát thêm bàn giao từ tin lặp | Đã giao đúng hai sổ và một túi, dù khách chưa mở lại trang |
| A7 | Sau giao, chấp nhận trả S1 theo chính sách; gửi `REF-RET-1` 216.000 từ `COL-A` | Ghi một quyền trả và một nghĩa vụ hoàn; chưa cộng tiền hoàn thành công khi mới gửi | Đã chấp nhận trả một sổ; hoàn 216.000 đang xử lý |
| A8 | Có bằng chứng `REF-RET-1` hoàn thành; sau đó cùng tin thu/hoàn được gửi lại | Hoàn thành công lũy kế 216.000, thu ròng 528.000; không thêm khoản thu, trả hàng hoặc hoàn | Cùng hồ sơ đã hoàn được cập nhật, không báo phải thanh toán lại |

Kết quả sau A8: một đơn, một khoản thu `COL-A` 744.000, đã giao S2 và T1, chấp nhận trả S1 và hoàn đúng 216.000. Giá trị phần khách giữ là S1 216.000 + T1 288.000 + phí 24.000 = **528.000**, khớp thu ròng 744.000 − 216.000. Nghĩa vụ mua ban đầu 744.000 vẫn được lưu cùng điều chỉnh trả hàng; không tạo công nợ giả 216.000 vì lấy thu ròng so với tổng cũ. Việc không tải trang cảm ơn không tạo “đơn bỏ dở” mới.

Bộ đầu ra nghiệm thu của ca phải truy được từ bằng chứng đến quyền cụ thể:

| Mã | Cho trước – Khi | Kết quả và bằng chứng cần đối chiếu |
|---|---|---|
| VM-1 | `TRY-A` chưa rõ, khách không trở lại; bằng chứng đủ thẩm quyền về `COL-A` tới trước khi đơn mất hiệu lực | Ghi thu 744.000 một lần; kiểm quyền S2, T1; không yêu cầu trang cảm ơn hoặc phát lần thu mới |
| VM-2 | Đã ghi tiền nhưng gián đoạn trước khi chốt đơn; cùng thông tin tới lại | Không tăng thu; tiếp tục đánh giá quyền hiện hành, chỉ một kết luận theo quyền còn hiệu lực; không tái giữ thêm S2, T1 |
| VM-3 | Đã giao; trả S1 được chấp nhận; `REF-RET-1` chưa rõ | Quyền hoàn 216.000 bị giữ cho hồ sơ này; đã hoàn thành công vẫn 0; không tạo khoản độc lập khi khách hỏi lại |
| VM-4 | `REF-RET-1` hoàn thành rồi cả tin thu và hoàn đến lặp | Thu 744.000, hoàn 216.000, ròng 528.000; một S đã trả, không trả quyển thứ hai; khách không bị đòi thêm tiền |

Bốn lựa chọn thiết kế của ca:

1. **Tách tab khỏi chứng cứ:** A3 không cần A5 nên khách mất kết nối vẫn được ghi nhận tiền; trang xem lại chỉ phản ánh kết quả đã kiểm tra.
2. **Nhận diện khoản thu thay vì đếm thông báo:** `EV-A1`, `EV-A2` và tra cứu cùng quy về `COL-A`; nhiều đường phát hiện không sinh nhiều hiệu lực thu hoặc lệnh kho.
3. **Kiểm quyền tại điểm tiếp tục và bàn giao:** đủ tiền không vượt qua lệnh chặn hủy hoặc quyết định hết hạn; khôi phục sau gián đoạn dùng hiện trạng, không phát lại quyền từ ảnh chụp cũ.
4. **Giữ phân bổ giá và nguồn hoàn:** 216.000 là thực trả của một sổ, không phải 240.000 niêm yết; hoàn nối về `COL-A`, tách việc gửi yêu cầu khỏi kết quả thành công để không vừa tạo nợ giả vừa hoàn lặp.

**Nhánh biên thay thế, không cộng vào A3–A8:** nếu trước A3 quyết định hết hạn hợp lệ đã đóng đơn và túi cuối được khách khác giữ, vẫn ghi `COL-A` 744.000 nhưng không bàn giao S2 hoặc T1. Theo chính sách không thực hiện đơn, lập nghĩa vụ hoàn **744.000 gồm cả phí**; không áp dụng thêm hoàn trả sổ 216.000 của nhánh đã giao. Khi lệnh hoàn chưa có kết quả cuối, báo đang xử lý; tin thu đến lại không mở thêm nghĩa vụ. Mục 7 trình bày đầy đủ nhánh B này.

Luồng quyết định ở mức nghiệp vụ:

```mermaid
flowchart TD
    A["Có bằng chứng từ nguồn hoặc yêu cầu tra cứu"] --> B["Tìm đúng đơn, lần thử và khoản thu"]
    B --> C{"Đủ căn cứ đã thu thật, đúng nguồn và liên kết?"}
    C -->|Chưa| D["Giữ tình trạng chưa rõ; tra cứu hoặc đối chiếu có người phụ trách"]
    D -->|Có thêm bằng chứng| B
    C -->|Đủ| E{"Khoản thu thật đã ghi nhận?"}
    E -->|Có| F["Đối chiếu hồ sơ cũ; không cộng tiền lần nữa"]
    E -->|Chưa| G["Ghi khoản thu đúng một lần và giữ liên kết nghĩa vụ"]
    F --> H["Đánh giá tiền, quyền hàng và yêu cầu hủy hiện hành"]
    G --> H
    H --> I{"Đơn còn quyền thực hiện?"}
    I -->|Không| J["Không phục hồi hàng; giải quyết tiền sau đóng đơn"]
    I -->|Có| K{"Tiền đáp ứng đúng phần nghĩa vụ còn thực hiện?"}
    K -->|Thiếu hoặc sai lệch| L["Chặn giao vượt chính sách; xử lý phần thiếu hoặc sai liên kết"]
    K -->|Đủ hoặc dư| M["Tách tiền dư thành nghĩa vụ riêng; kiểm quyền từng số lượng"]
    M --> N["Tiếp tục đúng phần được phép; hoàn tất tác động còn thiếu không lặp"]
    J --> O["Theo dõi nghĩa vụ hoàn và thông tin khách đúng bằng chứng"]
    N --> O
```

Không có nút “trình duyệt đã quay về” trong điều kiện cho phép ghi nhận khoản thu. Đường quay về có thể giúp khách xem nhanh kết quả, nhưng không sở hữu sự thật về tiền.

## 5. Hợp đồng bằng chứng mà BA cần đặc tả

### 5.1. Thông tin cần có để xử lý một khoản thu

BA không cần tự thiết kế giao thức bảo mật, nhưng phải xác định nhóm thực hiện cần chứng minh được điều gì trước khi thay đổi trạng thái tiền hoặc quyền đơn.

| Nhóm thông tin | Câu hỏi bắt buộc | Kết quả nếu chưa đủ |
|---|---|---|
| Nguồn và tính hợp lệ | Thông tin đến từ nguồn được chấp nhận, đúng môi trường và đúng người bán không? | Không tự xác nhận tiền chỉ từ tham số trang quay về hoặc nội dung khách cung cấp |
| Danh tính giao dịch | Mã khoản thu nào, thuộc lần thử nào, có phải khoản đã ghi nhận không? | Tra cứu và đối chiếu; không tạo một khoản mới chỉ vì nhận thêm thông báo |
| Liên kết nghĩa vụ | Có chứng minh được khoản thu thuộc đúng đơn và phiên nghĩa vụ không? | Giữ hồ sơ tiền chưa gán hoặc sai lệch có người xử lý, không gán tùy ý |
| Số tiền và tiền tệ | Đã thu bao nhiêu, bằng tiền tệ nào, có khớp phần cần trả không? | Phân loại thiếu/dư/sai loại tiền theo chính sách; không chỉ đổi nhãn “đã trả” |
| Ý nghĩa kết quả | Đây là thu thật, giữ tiền, tiếp nhận hay kết quả còn chưa rõ? | Không cấp quyền giao vượt quá mức bằng chứng |
| Thời điểm và thứ tự | Sự kiện xảy ra khi nào, được biết khi nào; có phải kết quả cũ đến trễ không? | Không lấy bản tin đến sau cùng ghi đè mọi kết quả trước |
| Quyền thực hiện hiện hành | Đơn, giữ chỗ và yêu cầu hủy/dừng còn thế nào tại điểm ra quyết định? | Không phục hồi hàng hoặc quyền giao chỉ vì tìm thấy tiền |

Số tiền bị trừ phí dịch vụ khi nhà cung cấp chuyển cho cửa hàng không mặc nhiên là số khách còn thiếu. Ví dụ `COL-A` thu 744.000 nhưng một báo cáo chuyển tiền thể hiện số ròng sau phí thấp hơn: phải đối chiếu khoản thu gốc và phí riêng, không tự mời khách trả thêm phần chênh lệch.

### 5.2. Nguồn thay thế khi khách không còn trang

Cửa hàng cần ít nhất một đường có thể kiểm tra kết quả độc lập với tab của khách: thông báo giữa các hệ thống, tra cứu trạng thái từ nguồn chịu trách nhiệm hoặc đối chiếu các khoản thu. Không coi một đường duy nhất không phản hồi là bằng chứng giao dịch thất bại.

Phân tích từng đường bằng bốn câu hỏi:

1. Đường này cung cấp bằng chứng cho khoản thu hay chỉ báo tiến độ giao thông tin?
2. Nếu nó mất hoặc đến lặp, ai phát hiện và kết quả được khôi phục từ đâu?
3. Nếu nó mâu thuẫn với dữ liệu đang có, quy tắc đối chiếu và người chịu trách nhiệm là gì?
4. Khi chưa có kết luận, đơn, hàng và thông báo cho khách giữ trạng thái nào?

Phản hồi “đã nhận thông báo” chỉ nói cửa hàng đã nhận một bản tin. Nó không đồng nghĩa với toàn bộ tác động lên đơn đã hoàn tất. Tương tự, lỗi xử lý nội bộ không đảo ngược khoản thu đã xảy ra ở nguồn.

## 6. Quản lý trạng thái: chưa biết khác với thất bại

### 6.1. Tách các trục trạng thái

| Trục | Ví dụ trạng thái cần phân biệt | Không được suy diễn sang trục khác |
|---|---|---|
| Giao diện khách | Đã rời trang; đang xem; yêu cầu xem lại | Đã rời trang không suy ra tiền chưa thu |
| Lần thử thanh toán | Đang xử lý; chưa rõ; đã có kết quả cuối | Một lần thử lỗi không phủ nhận khoản thu của lần khác |
| Khoản thu | Chưa xác minh; thu thành công; sai liên kết; thu dư | Thu thành công không tự phục hồi đơn đã hủy |
| Đơn và từng dòng | Chờ; được chấp nhận thực hiện; đã hủy một phần/toàn bộ; đã giao | Đơn bị hủy không làm khoản thu thật biến mất |
| Giữ chỗ và thực hiện hàng | Còn hạn; đã giải phóng; đã dùng; đang dừng | Đủ tiền không lấy lại quyền giữ đã thuộc khách khác |
| Nghĩa vụ hoàn và lần hoàn | Phải hoàn; đang thực hiện; chưa rõ; thành công; thất bại | Gửi lệnh hoàn không suy ra khách đã nhận tiền |

Không cần hiển thị mọi nhãn kỹ thuật cho khách. Tuy nhiên dữ liệu nghiệp vụ phải giữ đủ phân biệt để hỗ trợ và kiểm thử không trả lời sai.

### 6.2. Bảng quyết định tối thiểu

| Bằng chứng về tiền | Tình trạng đơn/hàng hiện hành | Quyết định phù hợp với chính sách bài |
|---|---|---|
| Chưa rõ | Đơn còn hiệu lực, giữ hàng còn hạn | Theo dõi/tra cứu, chưa cho giao, không tạo thêm lần trả chỉ vì tab đóng |
| Thu đúng đủ 744.000 | Đơn và S2, T1 còn hợp lệ | Chấp nhận tiếp tục; giữ một khoản thu, một bộ quyền thực hiện |
| Thu đúng đủ 744.000 | Đơn đã hủy và hàng đã giải phóng | Ghi tiền, chặn thực hiện đơn cũ, lập nghĩa vụ giải quyết/hoàn theo chính sách |
| Thu được 700.000 | Nghĩa vụ vẫn 744.000, chưa có chính sách giao thiếu | Chưa đủ tiền; nêu thiếu 44.000, không tự chia hàng để giao |
| Hai khoản thật mỗi khoản 744.000 | Nghĩa vụ chỉ 744.000 | Ghi tổng thu 1.488.000, phân bổ 744.000, xử lý dư 744.000 đúng nguồn |
| Chỉ giữ tiền chưa thu | Chính sách yêu cầu đã thu để giao | Chưa coi là đủ căn cứ giao; nếu hủy thì xử lý quyền giữ theo phương thức, không gán nhầm hoàn khoản đã thu |
| Thu đã xác minh nhưng sai đơn/tiền tệ | Chưa có liên kết hợp lệ | Giữ hồ sơ sai lệch, không cấp quyền giao tùy tiện |

Một trạng thái “đang kiểm tra” phải đi cùng nơi theo dõi, thời điểm đánh giá lại và trách nhiệm xử lý. Để đơn chờ vô hạn mà không có ai nhận việc cũng là một lỗi nghiệp vụ, dù giao diện không nói sai.

## 7. Khi tiền được biết muộn hơn quyết định hết hạn

### 7.1. Hai thời điểm không được đánh đồng

**Thời điểm nguồn thu tiền** và **thời điểm cửa hàng đủ bằng chứng để quyết định** có thể khác nhau. Nếu dùng thời điểm khách đóng trang làm mốc thất bại, cửa hàng dễ hủy sai. Nếu chỉ dùng thời điểm nhận thông báo làm thời điểm thu, cửa hàng lại mất dấu vì sao khách có bằng chứng bị trừ trước đó.

Hồ sơ phải giữ được cả thời điểm phát sinh ở nguồn, thời điểm cửa hàng biết, thời điểm chấp nhận/hủy đơn và bằng chứng quyền hàng. Các mốc phục vụ đối chiếu, không tự thay thế quy tắc quyết định thắng trong cạnh tranh.

Trong chính sách của Nếp, tại hạn giữ hàng:

- Nếu quyết định chấp nhận khoản thu đủ tiền đã được xác lập hợp lệ trên đơn còn hiệu lực, tác vụ hết hạn không được hủy tiếp cùng phần hàng.
- Nếu quyết định hết hạn hợp lệ đã đóng đơn và trả quyền giữ trước khi có quyết định chấp nhận tiền, thông tin tiền đến sau không tự phục hồi đơn.
- Nếu biết có giao dịch chưa rõ trước hạn, cửa hàng tra cứu theo quy trình đã chốt. Không vì khách đóng trang mà giải phóng sớm, cũng không tự gia hạn vô hạn. Mọi gia hạn phải có chính sách, mốc và nguồn tồn cho phép; tình huống bài không mặc nhiên có gia hạn.

Đây là chính sách lựa chọn của bài. Doanh nghiệp có thể chọn một cơ chế giữ chờ đối chiếu khác, nhưng phải mô tả giới hạn của cơ chế đó trước, không chỉ nói “ưu tiên khách” rồi tùy người vận hành quyết định.

### 7.2. Nhánh B: đã thu nhưng đơn cũ không còn quyền hàng

Nhánh B **thay thế nhánh A**, không cộng dồn tiền hoặc hàng giữa hai nhánh. Dữ kiện ban đầu vẫn là `NEP-731`, S2, T1 và 744.000.

| Mốc | Sự kiện | Kết quả phải bảo toàn |
|---|---|---|
| B0 | Khách xác nhận tại nguồn và đóng trang; cửa hàng chưa có kết quả cuối | Không tuyên bố thất bại chỉ vì khách rời trang |
| B1 | Tới hạn; theo chính sách, quyết định hết hạn hợp lệ đóng đơn và giải phóng S2, T1 | Đơn cũ mất quyền thực hiện; giữ lịch sử và lý do |
| B2 | Một đơn khác giữ hợp lệ chiếc túi T cuối cùng | Không lấy chiếc túi này trả lại cho đơn cũ chỉ vì tiền xuất hiện sau |
| B3 | Cửa hàng xác minh `COL-A` đã thu 744.000, kể cả nguồn cho biết thu trước B1 | Ghi thu đúng một lần, liên kết đơn đã đóng, mở ngoại lệ tiền sau hủy |
| B4 | Chính sách yêu cầu hoàn toàn bộ vì cửa hàng không thực hiện đơn | Nghĩa vụ hoàn 744.000 gồm hàng 720.000 và phí 24.000; không cấp lệnh giao S2 riêng |
| B5 | Yêu cầu hoàn đã được tiếp nhận nhưng kết quả chưa rõ | Đã thu 744.000, phải giải quyết 744.000; chưa báo đã hoàn thành công |
| B6 | Có bằng chứng hoàn thành 744.000 | Đóng nghĩa vụ hoàn đúng một lần; đơn vẫn hủy, không tạo lại quyền giữ |

Vì sao không giao hai quyển sổ còn sẵn rồi hoàn túi? Khách đã mua một nghĩa vụ toàn đơn và nhánh B đang áp dụng chính sách không thực hiện đơn đã đóng. Việc giao thiếu, đổi hàng hoặc tạo đơn mua lại là phương án khác, cần điều kiện và sự đồng ý phù hợp. Không được âm thầm chuyển khách sang phương án đó chỉ để giảm số phải hoàn.

Cũng không tự hoàn 824.000 theo tổng trước ưu đãi. Khách đã thực trả 744.000; quyền hoàn phải xuất phát từ khoản đã thu và chính sách của đơn, không từ bảng giá hiện tại.

### 7.3. Nhận tiền và hết hạn cùng xảy ra

Tiêu chí quan trọng là **kết quả nghiệp vụ nhất quán**, không phải lựa chọn công nghệ khóa hay hàng đợi nào:

1. Chỉ có một kết luận có hiệu lực về quyền tiếp tục của cùng phạm vi hàng.
2. Nếu tiếp tục thắng, giữ chỗ không bị giải phóng sau đó bởi một tác vụ hết hạn dùng dữ liệu cũ.
3. Nếu hết hạn thắng, nhận tiền không lén tạo lại quyền hàng; tiền được chuyển sang xử lý ngoại lệ.
4. Không có khoảng kết quả trong đó cả hai khách đều có quyền hợp lệ đối với sản phẩm cuối.
5. Mọi sự thật tiền vẫn được ghi nhận, kể cả khi nhánh đơn không thể tiếp tục.

Đối với nghiệm thu, cần chuẩn bị riêng hai lịch sự kiện thay thế nhau. Không viết một kịch bản trong đó vừa khẳng định đơn đã được chấp nhận trước hạn vừa mặc định tác vụ hết hạn sau đó có quyền hủy nó.

## 8. Khách quay lại, gửi lại và nguy cơ bị thu hai lần

### 8.1. Xem lại không phải mua lại

Khi khách mở ứng dụng lần nữa, trang giỏ hàng có thể vẫn chứa các sản phẩm cũ. Không vì vậy mà suy khách muốn tạo một đơn thứ hai. Cần có đường tìm lại đơn đã tồn tại và cho biết rõ đơn đang chờ xác minh, đã nhận tiền hay đã đóng.

Các hành vi cần phân biệt:

| Hành vi | Ý nghĩa nghiệp vụ | Tác động không được tự sinh |
|---|---|---|
| Tải lại trang kết quả | Muốn xem lại kết quả của cùng lần mua | Đơn mới, giữ hàng mới, lần trả tiền mới |
| Gửi lại cùng yêu cầu đặt hàng | Có thể là truyền lại vì khách chưa nhận phản hồi | Thêm đơn hoặc nhân lượt dùng mã |
| Bấm “kiểm tra thanh toán” | Muốn tra cứu kết quả đã có | Một khoản thu mới |
| Chọn thanh toán lại khi lần trước chưa rõ | Một hành động có rủi ro thu hai lần | Mời trả ngay mà không cảnh báo/đối chiếu theo chính sách |
| Khách chủ động xác nhận mua mới | Một ý định mới, phải có quy trình và nghĩa vụ riêng | Tự gộp/xóa lịch sử khoản thu cũ |

Trong chính sách thận trọng của bài, khi `TRY-A` chưa rõ, thao tác chính là kiểm tra/nhận hỗ trợ chứ chưa mở một lần trả mới. Chặn trên màn hình là chưa đủ: nếu khách còn liên kết cũ hoặc đồng thời thao tác tại nơi khác, cửa hàng vẫn phải nhận diện và giải quyết mọi khoản thu thật xuất hiện.

### 8.2. Thông báo trùng khác với thu tiền hai lần

Hai tình huống sau có kết quả tiền rất khác nhau:

- `EV-A1`, `EV-A2` và kết quả tra cứu đều nói về `COL-A` 744.000: tổng thu vẫn **744.000**.
- `COL-A` và `COL-B` là hai khoản thu thật, mỗi khoản 744.000: tổng thu **1.488.000**, dù cùng thuộc đơn `NEP-731`.

Không bỏ qua `COL-B` chỉ vì đơn đã mang nhãn đã trả. Ngược lại, không cộng hai lần `COL-A` chỉ vì mã thông báo hoặc kênh nhận khác nhau.

### 8.3. Nhánh C: khách đã thanh toán lần nữa trước khi biết kết quả cũ

Nhánh C độc lập với nhánh B. Giả sử đơn còn hợp lệ, nguồn xác nhận cả `COL-A` và `COL-B` đã thu 744.000. Chính sách tình huống đã phân bổ `COL-A` đáp ứng đơn, còn `COL-B` là tiền dư.

| Khoản | Thu thật | Phần đáp ứng nghĩa vụ 744.000 | Phải trả lại do thu dư |
|---|---:|---:|---:|
| `COL-A` | 744.000 | 744.000 | 0 |
| `COL-B` | 744.000 | 0 | 744.000 |
| Tổng | **1.488.000** | **744.000** | **744.000** |

Cửa hàng có thể tiếp tục phần đơn hợp lệ theo chính sách trong khi nghĩa vụ trả lại tiền dư được theo dõi riêng. Tuy nhiên phải giữ riêng 744.000 cần trả khách, không coi toàn bộ 1.488.000 là tiền bán hàng hoặc quyền mua thêm sản phẩm.

Lệnh hoàn `REF-EX-1` liên kết `COL-B` và nghĩa vụ dư 744.000. Nếu phản hồi bị mất, thao tác tra cứu hoặc thử lại phải tiếp tục giải quyết cùng nghĩa vụ. Không tạo một khoản hoàn độc lập 744.000 nữa chỉ vì khách gửi lại khiếu nại hoặc nhân viên mở lại hồ sơ.

Nếu chưa chứng minh `COL-B` là khoản thu thật khác với `COL-A`, trước hết phải đối chiếu danh tính giao dịch. “Khách gửi hai ảnh” hoặc “có hai thông báo” chưa đủ để lập hai khoản thu và hoàn một khoản tưởng tượng.

## 9. Hủy hoặc trả một phần sau khi đã khôi phục đúng kết quả tiền

Việc khách đóng trang chỉ giải thích khoảng trống thông tin. Nó không thay đổi giá từng dòng, cách phân bổ giảm, quyền hủy/trả hoặc hạn mức hoàn đã chốt của đơn.

### 9.1. Hoàn một quyển sổ, không hoàn một nửa tổng đơn

Xét nhánh A: chỉ có `COL-A` 744.000, đơn đã tiếp tục và được giao. Sau đó cửa hàng chấp nhận trả **một quyển sổ S**, áp dụng dữ kiện giá và chính sách ở mục 3.

```text
Giảm phân bổ cho S:        80.000 × 480.000 / 800.000 = 48.000
Thực trả S2:             480.000 − 48.000 = 432.000
Thực trả một quyển S:     432.000 / 2 = 216.000
Hoàn do trả S1:           216.000
Giá trị còn được giữ:     S1 216.000 + T1 288.000 + phí 24.000 = 528.000
Đối chiếu:               744.000 − 216.000 = 528.000
```

Không hoàn 240.000 theo giá niêm yết, không hoàn 372.000 bằng nửa tổng đơn, cũng không tính lại giá túi hoặc tước giảm của quyển sổ còn giữ. Những cách đó không khớp chính sách của tình huống.

### 9.2. Tách hoàn tiền dư khỏi hoàn do trả hàng

Nếu xét tiếp **trong riêng nhánh C**, sau khi xử lý thu hai lần, khách trả một quyển S được chấp nhận. Khi đó có hai nghĩa vụ hoàn khác nguyên nhân và nguồn:

| Nghĩa vụ | Nguồn thu được gắn | Mức hoàn theo tình huống | Không được nhầm thành |
|---|---|---:|---|
| Trả lại tiền dư do hai lần thu | `COL-B` | 744.000 | Giảm giá thêm, mua thêm hoặc hoàn cho hàng trả |
| Hoàn do trả một quyển S | `COL-A` | 216.000 | Hoàn tiếp 216.000 từ `COL-B` sau khi nguồn này đã hoàn hết |
| Tổng hoàn khi cả hai đã thành công | Hai nguồn tương ứng | **960.000** | Một khoản hoàn 960.000 vượt trên một khoản thu 744.000 |

Tổng thu 1.488.000 trừ tổng hoàn thành công 960.000 bằng 528.000. Phần còn lại giải thích được bằng một sổ 216.000, một túi 288.000 và phí 24.000. Mỗi nguồn vẫn tuân thủ hạn mức của chính nó.

Nếu hoàn 744.000 của `COL-B` còn đang xử lý, chỉ được nói nghĩa vụ đó đang chờ. Không trừ nó khỏi báo cáo “đã hoàn thành công”. Có thể tách các số sau để tránh nhầm:

- **Thu thực tế đã xác minh:** tổng các khoản thu thật khác nhau.
- **Hoàn đã thành công:** số tiền đã có bằng chứng hoàn thành.
- **Nghĩa vụ còn phải hoàn:** quyền khách chưa được giải quyết xong, kể cả lệnh đã gửi.
- **Giá trị phần đơn được thực hiện:** giá hàng/phí hợp lệ theo chính sách, không cộng tiền dư.

Khi tất cả nghĩa vụ được nhận diện đầy đủ, bốn số phải đối chiếu được với nhau. Tiền còn nằm trong luồng xử lý không vì thế trở thành tiền cửa hàng được giữ.

### 9.3. Yêu cầu hủy đang chờ trong lúc kết quả thu xuất hiện

Khách có thể đóng trang, nghĩ trả tiền lỗi rồi yêu cầu hủy. Trong lúc kiểm tra hủy, nguồn báo đã thu thành công. Không nên để nhóm tiền tự mở quyền giao chỉ vì vừa đủ tiền, trong khi nhóm vận hành đang dừng một phần hàng.

Cần xác định đúng phạm vi yêu cầu: cả đơn, một dòng hay một đơn vị. Sau đó:

1. Ghi nhận khoản thu thật và giữ lịch sử yêu cầu hủy riêng.
2. Không coi “đã nhận yêu cầu hủy” là “đã hủy”, nhưng cũng không bỏ qua lệnh chặn đang có hiệu lực.
3. Phân xử trên quyền thực hiện hiện hành của đúng số lượng.
4. Nếu hủy được chấp nhận, xác định nghĩa vụ hoàn từ giá thực trả của phần hủy.
5. Nếu không hủy được vì hàng đã bàn giao, thông báo đúng kết luận và chuyển sang chính sách trả hàng nếu phù hợp; không tự sinh hoàn trước khi có căn cứ.

Tiền và yêu cầu hủy đều phải được nhìn thấy trong hồ sơ. Một bộ phận không được xóa sự thật của bộ phận kia chỉ bằng cách ghi đè nhãn trạng thái cuối.

## 10. Trải nghiệm khách hàng và xử lý vận hành

### 10.1. Thông báo phải phản ánh điều đã biết

Các câu dưới đây là mẫu nội dung sản phẩm để phân tích, không phải yêu cầu gửi liên hệ ra ngoài.

| Tình trạng đã xác minh | Nội dung phù hợp | Nội dung cần tránh |
|---|---|---|
| Khách rời trang, kết quả còn chưa rõ | “Đơn NEP-731 đang được kiểm tra kết quả thanh toán. Bạn chưa cần thanh toán lại trong lúc chờ xác minh.” | “Bạn đã thoát nên thanh toán thất bại.” |
| Đã thu 744.000 và đơn còn hiệu lực | “Đã ghi nhận 744.000 cho đơn NEP-731. Đơn đang tiếp tục được xử lý.” | “Bạn phải mở lại trang cảm ơn để đơn được công nhận.” |
| Đã thu nhưng đơn đã hết quyền thực hiện | “Đã ghi nhận khoản thu cho đơn đã đóng. Cửa hàng đang xử lý hoàn theo hồ sơ; đơn chưa được phục hồi.” | “Đã nhận tiền nên chắc chắn sẽ có hàng.” |
| Đã lập hoàn, kết quả chưa rõ | “Yêu cầu hoàn đang được kiểm tra. Hồ sơ vẫn giữ nguyên số tiền cần trả lại.” | “Đã gửi lệnh nên bạn đã nhận lại tiền.” |
| Xác minh hai khoản thu thật | “Có hai khoản thu cho cùng đơn; phần vượt nghĩa vụ đang được giải quyết riêng.” | “Đơn chỉ có một nên hệ thống không thể thu hai lần.” |

Không đưa dữ liệu nhạy cảm hoặc toàn bộ chi tiết phương tiện thanh toán vào thông báo. Trang tra cứu phải chỉ hiển thị thông tin cho người có quyền; biết mã đơn không mặc nhiên đủ quyền xem dữ liệu cá nhân của người mua khác.

### 10.2. Hồ sơ hỗ trợ phải trả lời được câu hỏi của khách

Hỗ trợ không nên chỉ nhìn một nhãn “chờ”. Một màn hình hoặc bản bàn giao vận hành cần phân biệt được:

- Đơn nào, nghĩa vụ bao nhiêu, phiên giá nào và phần hàng nào còn hiệu lực.
- Lần thử nào đang chưa rõ; lần nào đã có khoản thu thật.
- Căn cứ xác minh gần nhất, nguồn phát sinh, thời điểm biết và kết quả đối chiếu.
- Khoản thu nào đã được cộng; thông báo nào chỉ là bản nhắc lại.
- Giữ chỗ còn hay đã giải phóng; ai/cơ chế nào đã chốt hủy hoặc tiếp tục.
- Nếu phải hoàn: nguyên nhân, số tiền, nguồn gốc, mức đã thành công và phần còn chờ.
- Người/nhóm đang nhận xử lý, thời điểm cần đánh giá lại và đường chuyển ngoại lệ.

Nhân viên có thể ghi nhận bằng chứng khách cung cấp để tra cứu, nhưng không tự đổi đơn thành đã trả chỉ vì nhìn ảnh giao dịch. Nếu có quy trình xử lý thủ công được phép, nó cần điều kiện, thẩm quyền, lý do và dấu vết riêng. Không được dùng nó để bỏ qua quyền hàng hoặc làm khoản thu biến mất.

### 10.3. Khôi phục sau gián đoạn không được tạo tác động mới

Một hệ thống có thể gián đoạn sau khi ghi khoản thu nhưng trước khi cập nhật trạng thái đơn; hoặc đã cập nhật đơn nhưng chưa gửi thông báo. BA cần mô tả kết quả cuối mong muốn khi xử lý tiếp:

| Điểm gián đoạn | Kết quả khi khôi phục |
|---|---|
| Nguồn đã thu, cửa hàng chưa có bằng chứng | Tìm lại khoản thu và liên kết, không yêu cầu khách trả lại chỉ vì thiếu trang quay về |
| Đã ghi `COL-A`, chưa quyết định tiếp tục đơn | Dùng khoản đã có để đánh giá quyền hiện hành, không cộng thu lần hai |
| Đơn đã tiếp tục, thông báo khách chưa gửi | Khôi phục thông tin khách theo chính sách, không cấp thêm quyền giao hoặc giữ hàng |
| Hoàn đã gửi nhưng không rõ kết quả | Tra cứu đúng lần hoàn và nghĩa vụ cũ, không tự tạo hai khoản hoàn độc lập |
| Đơn đã đóng, sau đó mới tìm thấy tiền | Mở lại hồ sơ giải quyết tiền nếu cần, không phục hồi quyền hàng ngoài chính sách |

Không cần hứa mọi bước xảy ra cùng một lúc. Điều cần bảo đảm là sự gián đoạn có thể được phát hiện, tiếp tục đúng hồ sơ và đi tới kết quả tiền–hàng nhất quán mà không nhân đôi tác động.

## 11. Tiêu chí nghiệm thu theo tác động quan sát được

Các tiêu chí dưới đây dùng chính sách và số liệu đã nêu, không phải danh sách nhãn giao diện cần có. Mỗi ca phải quan sát cả tiền, đơn và quyền thực hiện liên quan.

| Mã | Cho trước và hành động | Kết quả mong đợi |
|---|---|---|
| AC-01 | Đơn còn hiệu lực; khách đóng tab trước khi cửa hàng biết kết quả | Không tự hủy sớm hoặc tự đánh dấu thất bại; giữ chỗ theo hạn gốc, kết quả tiền còn chờ xác minh |
| AC-02 | Khách không quay lại; nguồn xác minh `COL-A` thu đúng 744.000; quyền hàng còn hợp lệ | Một khoản thu 744.000 được ghi nhận; đơn tiếp tục đúng S2, T1 mà không cần trang cảm ơn |
| AC-03 | Trang khách hiển thị lỗi nhưng nguồn có bằng chứng thu đủ, đơn còn hợp lệ | Dùng bằng chứng tiền hợp lệ; không ép trả lại, không để lỗi trang phủ nhận khoản thu |
| AC-04 | Trang hoặc tham số quay về nói thành công nhưng chưa có căn cứ đủ thẩm quyền | Không cấp quyền giao; theo dõi/tra cứu kết quả, không dùng dữ liệu giao diện làm xác nhận tiền |
| AC-05 | `EV-A1`, `EV-A2` và đối chiếu cùng đề cập `COL-A` | Tổng thu vẫn 744.000; chỉ một bộ quyền thực hiện, không nhân số giữ hàng hay lượt ưu đãi |
| AC-06 | Khách mở lại đơn hoặc gửi lại cùng yêu cầu mua sau khi mất phản hồi | Trả về đúng hồ sơ đã có theo danh tính yêu cầu; không thêm đơn và không phát lại thu tiền chỉ để hiển thị kết quả |
| AC-07 | `TRY-A` chưa rõ và khách muốn thanh toán lần nữa | Hiển thị tình trạng chưa rõ và đường kiểm tra theo chính sách; không mặc định lần trước thất bại; mọi khoản thu thật về sau vẫn được đối chiếu |
| AC-08 | Hai khoản thật `COL-A`, `COL-B` mỗi khoản 744.000, nghĩa vụ chỉ 744.000 | Ghi đủ thu 1.488.000, phân bổ 744.000, giữ nghĩa vụ dư 744.000; không bỏ khoản thứ hai hoặc tạo thêm hàng |
| AC-09 | Một nguồn chỉ xác nhận giữ hạn mức, đơn yêu cầu đã thu mới thực hiện | Không coi đủ tiền để giao; không lập hoàn khoản đã thu khi thực tế chỉ có quyền giữ chưa dùng |
| AC-10 | Thu 700.000 thay vì 744.000, không có chính sách chấp nhận thiếu | Chưa đủ tiền; thiếu 44.000; không tự giảm giá hoặc tự chọn một phần hàng để giao |
| AC-11 | Thông tin thu không khớp đơn, người bán hoặc tiền tệ theo quy tắc xác minh | Đưa vào sai lệch có trách nhiệm xử lý; không gán tùy tiện vào `NEP-731` và không cấp quyền giao |
| AC-12 | Quyết định chấp nhận tiền đủ hợp lệ thắng khi đơn còn hiệu lực; sau đó tác vụ hết hạn cũ chạy | Giữ kết luận tiếp tục, không giải phóng lại S2, T1 hoặc cho khách khác cùng quyền trên hàng đã chấp nhận |
| AC-13 | Quyết định hết hạn hợp lệ đã đóng đơn; túi cuối được đơn khác giữ; sau đó xác minh thu 744.000 | Ghi tiền, không phục hồi quyền hàng, không lấy túi của đơn khác; theo chính sách lập nghĩa vụ hoàn toàn bộ 744.000 |
| AC-14 | Nhánh AC-13 đã gửi hoàn nhưng chưa có kết quả cuối; cùng thông báo thu đến lặp | Không lập thêm nghĩa vụ/hoàn độc lập; chưa báo đã hoàn; đơn vẫn đóng |
| AC-15 | Nhánh A đã giao; trả S1 được chấp nhận | Hoàn đúng 216.000 từ nguồn phù hợp; giữ giá phần còn lại 528.000 gồm phí; không xét lại ngưỡng mã theo chính sách bài |
| AC-16 | Nhánh C có hoàn dư `COL-B` 744.000 và hoàn trả S1 từ `COL-A` 216.000 | Theo dõi hai nguyên nhân/nguồn; khi hoàn đủ, tổng hoàn 960.000 và thu ròng 528.000; không vượt hạn mức nguồn |
| AC-17 | Có lệnh chặn hủy/dừng hợp lệ trên một đơn vị khi khoản thu đủ vừa được xác minh | Ghi nhận tiền nhưng chưa cho giao đơn vị đang chặn; đánh giá phần khác theo đúng phạm vi, không xóa yêu cầu hủy |
| AC-18 | Gián đoạn sau khi ghi `COL-A` nhưng trước khi quyết định đơn; xử lý tiếp nhận lại cùng thông tin | Không cộng thu lần nữa; đánh giá quyền đơn hiện hành và đi tới đúng một kết luận tiếp tục hoặc xử lý sau hủy |

Nên bổ sung các ca kiểm chứng cách khách xem lại kết quả và cách nhân viên tìm hồ sơ tiền. Tuy nhiên một màn hình hiển thị đúng chưa đủ chứng minh số tiền, số lượng và nghĩa vụ phía sau đã đúng.

## 12. Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả | Hướng sửa ở mức nghiệp vụ |
|---|---|---|
| Đóng trang là hủy giao dịch | Hủy hoặc mời thanh toán lại khi tiền đã thu | Tách hành vi giao diện, yêu cầu hủy và kết quả thu có bằng chứng |
| Chỉ cập nhật đơn trong đường quay về | Đơn chờ mãi dù đã có tiền khi khách không quay lại | Có đường xác minh độc lập và cơ chế phát hiện trường hợp bị bỏ sót |
| Mọi trạng thái “đang chờ” có cùng ý nghĩa | Không biết đang chờ khách, chờ nguồn hay chờ xử lý nội bộ | Đặt câu hỏi về bằng chứng còn thiếu, chủ thể nhận việc và hành động kế tiếp |
| Đã thu là tự động được giao mọi phần đơn | Giao hàng đã hủy, hết quyền hoặc đang bị dừng | Kiểm quyền hàng và yêu cầu hủy/dừng hiện hành ngoài điều kiện tiền |
| Không thấy thông báo nghĩa là chưa thu | Bỏ sót khoản thật và khuyến khích khách trả hai lần | Tra cứu/đối chiếu theo chính sách; giữ tình trạng chưa rõ cho đến khi đủ căn cứ |
| Hai thông báo là hai khoản thu | Thu ròng và tiền phải hoàn bị tăng giả | Đối chiếu danh tính khoản thu qua các mã thông báo và kênh nhận |
| Đơn đã đủ tiền thì bỏ qua mọi thông báo sau | Che mất lần thu thứ hai hoặc khoản tiền sai lệch thật | Vẫn ghi nhận/đối chiếu giao dịch mới; tách tiền dư khỏi nghĩa vụ bán |
| Dùng mã đơn làm mã chống lặp duy nhất cho mọi loại sự kiện | Không phân biệt được nhiều lần thử, hai khoản thu thật hoặc nhiều phần hoàn | Xác định danh tính cho từng loại tác động và liên kết giữa chúng |
| Nhận tiền muộn là giữ lại sản phẩm cuối cho đơn cũ | Tước quyền của khách khác hoặc bán vượt tồn | Áp dụng quy tắc thắng giữa tiếp tục và hết hạn; không hồi sinh quyền hàng ngầm |
| Gửi lệnh hoàn là ghi đã hoàn | Khách bị thông báo sai và khoản chờ không còn ai xử lý | Tách nghĩa vụ, lần thực hiện, trạng thái chưa rõ và bằng chứng hoàn thành |
| Hoàn theo giá đang niêm yết | Hoàn vượt hoặc thiếu so với quyền thực trả | Dùng phiên giá và phân bổ ưu đãi đã chốt, xét đúng phí và số lượng |
| Gộp hoàn tiền dư với hoàn trả hàng | Dùng sai nguồn hoặc vượt mức một khoản thu | Giữ nguyên nhân, nguồn và hạn mức cho từng nghĩa vụ hoàn |
| Phí nguồn làm tiền chuyển ròng thấp thì thu thêm khách | Bắt khách trả phí không thuộc nghĩa vụ đã chấp nhận | Đối chiếu thu gốc, phí dịch vụ và nghĩa vụ khách riêng |
| Mọi ca ngoại lệ đều để nhân viên tự quyết bằng đổi nhãn | Mất dấu tiền, hồi sinh hàng và khó giải thích khiếu nại | Quy định thẩm quyền, căn cứ, phạm vi tác động và dấu vết quyết định |

## 13. Bài thực hành

Bốn bài sau độc lập, không cộng dồn khoản thu hoặc giữ chỗ giữa các bài. Hãy viết kết quả tiền và quyền hàng trước khi mở phần đối chiếu; tránh chỉ trả lời “thành công” hoặc “thất bại”.

### Bài 1. Khách không thấy kết quả nhưng cửa hàng có đủ căn cứ

Đơn `BT-CLOSE-1` có một đèn 450.000 và phí giao 20.000; không giảm giá, phải trả trước đủ 470.000. Đơn và giữ chỗ còn hợp lệ. Khách xác nhận tại nguồn rồi đóng tab. Cửa hàng nhận hai thông báo có mã khác nhau và một kết quả tra cứu; cả ba cùng chứng minh khoản `P-1` thu thành công 470.000. Không có yêu cầu hủy.

Yêu cầu nộp:

1. Bảng tổng thu, số còn thiếu, số đơn và số đèn có quyền thực hiện sau khi nhận đủ ba thông tin.
2. Quyết định có cần khách mở lại trang để đơn được tiếp tục không, kèm căn cứ.
3. Hai tiêu chí nghiệm thu cho thông báo đến lặp và khách xem lại kết quả.
4. Một câu thông báo phù hợp khi khách trở lại và hỏi có cần trả lần nữa không.

<details>
<summary>Tự đối chiếu Bài 1</summary>

Tổng thu thật 470.000 từ một khoản `P-1`, không phải 1.410.000. Nghĩa vụ 470.000 đã đủ, còn thiếu 0, một đơn và một đèn có quyền thực hiện nếu các điều kiện hàng vẫn hợp lệ. Khách không phải mở lại trang cảm ơn để cửa hàng công nhận khoản thu.

Hai tiêu chí có thể viết:

- Cho trước đã ghi `P-1` 470.000; khi thông báo khác hoặc tra cứu nhắc lại cùng khoản, tổng thu vẫn 470.000 và không tạo thêm quyền giao/giữ đèn.
- Cho trước đơn đã được chấp nhận tiếp tục; khi khách mở lại kết quả, hiển thị cùng đơn đã nhận đủ tiền, không tạo lần mua hoặc yêu cầu thu mới.

Thông báo tham khảo: “Đã ghi nhận 470.000 cho đơn BT-CLOSE-1. Bạn không cần thanh toán lại; đơn đang tiếp tục được xử lý.” Không dùng câu này nếu chưa xác minh khoản thu hoặc quyền đơn đã thay đổi.

</details>

### Bài 2. Đã thu trước đó nhưng đơn hết quyền thực hiện

Đơn `BT-CLOSE-2` có một bộ ly thực trả 600.000 và phí giao 25.000, tổng 625.000. Cửa hàng áp dụng chính sách: đơn bị đóng hợp lệ vì hết hạn thì không tự phục hồi; nếu không thực hiện đơn, hoàn toàn bộ khoản đã thu gồm phí. Khách đóng trang, cửa hàng chưa biết kết quả. Tác vụ hết hạn hợp lệ đóng đơn và trả giữ chỗ. Một khách khác sau đó giữ hợp lệ bộ ly cuối. Kết quả tra cứu mới cho biết khoản `P-2` đã thu 625.000; thời điểm nguồn thu sớm hơn thời điểm đóng đơn. Không có thỏa thuận mua thay thế.

Yêu cầu nộp:

1. Quyết định về ghi nhận tiền, phục hồi đơn và quyền của khách đang giữ bộ ly cuối.
2. Mức phải hoàn và lý do không chỉ hoàn tiền hàng.
3. Cách thể hiện khi yêu cầu hoàn đang chờ kết quả.
4. Hai bằng chứng cần giữ để giải thích cho hỗ trợ vì sao “đã thu trước” không dẫn tới tự giao.

<details>
<summary>Tự đối chiếu Bài 2</summary>

Ghi thu thật 625.000, gắn với đơn đã đóng. Không tự phục hồi đơn, không lấy lại bộ ly đang được khách khác giữ hợp lệ và không yêu cầu khách cũ trả thêm để giữ một hàng không còn quyền. Dấu thời gian thu ở nguồn phải được lưu nhưng không tự đảo ngược chính sách kết luận quyền hàng hiện hành.

Nghĩa vụ hoàn toàn bộ là 625.000, gồm 600.000 tiền hàng và 25.000 phí, vì tình huống đã quy định không thực hiện đơn thì hoàn cả phí. Nếu hoàn chưa có kết quả cuối, số hoàn thành công vẫn 0; số còn phải giải quyết là 625.000. Không thông báo đã nhận lại tiền chỉ vì đã gửi yêu cầu.

Hỗ trợ cần xem được tối thiểu: (a) kết quả thu, mã `P-2`, thời điểm nguồn và thời điểm cửa hàng biết; (b) quyết định hết hạn hợp lệ, sự giải phóng giữ và quyền giữ mới của khách khác. Không chỉ lưu một trạng thái “hủy” mà mất toàn bộ lịch sử.

</details>

### Bài 3. Hai khoản thu thật rồi khách trả một phần

Dùng giá của `NEP-731`: S2 thực trả 432.000, T1 thực trả 288.000 và phí 24.000; tổng 744.000. Đơn còn hợp lệ và đã được giao. Sau khi khách đóng trang rồi thanh toán lần nữa, nguồn xác nhận hai khoản thật `Q-A` và `Q-B`, mỗi khoản 744.000. Chính sách đã phân bổ `Q-A` đáp ứng đơn, `Q-B` là tiền dư. Nghĩa vụ hoàn dư 744.000 từ `Q-B` mới được gửi, chưa có bằng chứng hoàn thành. Sau đó cửa hàng chấp nhận trả một quyển S, phải hoàn 216.000 từ `Q-A`; phí không hoàn. Chưa có khoản hoàn nào thành công.

Yêu cầu nộp:

1. Bảng tổng thu, hoàn thành công, nghĩa vụ còn phải hoàn và giá trị phần đơn cửa hàng được giữ tại thời điểm này.
2. Phân bổ nghĩa vụ hoàn theo nguồn và nguyên nhân.
3. Bảng tương tự sau khi cả hai khoản hoàn đã thành công.
4. Cách xử lý nếu cùng thông báo thu `Q-B` hoặc cùng yêu cầu trả sổ được gửi lại.

<details>
<summary>Tự đối chiếu Bài 3</summary>

Tại thời điểm chưa có hoàn thành công: tổng thu 1.488.000; hoàn thành công 0; nghĩa vụ còn phải hoàn 960.000 gồm tiền dư 744.000 từ `Q-B` và trả S1 216.000 từ `Q-A`. Giá trị phần đơn được giữ hợp lệ là 528.000. Cần phân biệt 1.488.000 thu thực tế đang được quản lý với 528.000 được giữ sau khi thực hiện đầy đủ nghĩa vụ.

| Thời điểm | Thu thật | Hoàn thành công | Còn phải hoàn | Giá trị được giữ hợp lệ |
|---|---:|---:|---:|---:|
| Chưa hoàn nào xong | 1.488.000 | 0 | 960.000 | 528.000 |
| Hoàn dư xong, hoàn trả S1 còn chờ | 1.488.000 | 744.000 | 216.000 | 528.000 |
| Cả hai hoàn thành công | 1.488.000 | 960.000 | 0 | 528.000 |

Không lập hoàn 960.000 trên riêng `Q-A` hoặc `Q-B` vì vượt mức một khoản thu 744.000 và mất liên kết nguyên nhân. `Q-A` hoàn 216.000, còn đáp ứng 528.000 cho phần được giữ; `Q-B` hoàn đủ 744.000, còn 0.

Nhận lại cùng thông báo `Q-B` không tăng tổng thu. Cùng yêu cầu trả S1 không được biến thành trả quyển thứ hai hoặc nghĩa vụ hoàn mới. Nếu lần hoàn mất phản hồi, tra đúng hồ sơ hiện hữu trước khi thực hiện tiếp theo chính sách; không coi gửi lại là quyền hoàn thêm.

</details>

### Bài 4. Hai kết luận cạnh tranh tại hạn giữ hàng

Đơn `BT-CLOSE-4` gồm một chuột máy tính thực trả 380.000 và phí giao 20.000, tổng 400.000. Đây là sản phẩm cuối. Khách đóng tab; nguồn sau đó cung cấp căn cứ thu đúng đủ 400.000. Chính sách giống mục 7: quyết định tiếp tục hoặc hết hạn phải có một kết luận quyền hàng nhất quán; nếu đơn đã đóng thì không tự phục hồi và phải hoàn toàn bộ vì không thực hiện. Không có gia hạn ngầm.

Xét hai lịch **thay thế nhau**:

- Lịch X: quyết định nhận tiền và tiếp tục đơn hợp lệ đã chốt khi giữ chỗ còn hiệu lực; một tác vụ hết hạn dùng ảnh chụp cũ chạy sau đó.
- Lịch Y: quyết định hết hạn hợp lệ đã đóng đơn và sản phẩm đã được khách khác giữ; sau đó mới có quyết định xử lý bằng chứng thu.

Yêu cầu nộp:

1. Bảng tiền, quyền của đơn cũ và cách xử lý tác vụ đến sau cho từng lịch.
2. Ba tiêu chí nghiệm thu đủ phân biệt hai lịch.
3. Giải thích vì sao không thể trả lời chung “bên thanh toán thành công thì luôn giao”.

<details>
<summary>Tự đối chiếu Bài 4</summary>

| Lịch | Khoản thu thật | Quyền thực hiện đơn cũ | Tác động đến sau |
|---|---:|---|---|
| X | 400.000 một lần | Được tiếp tục một chuột theo quyết định hợp lệ | Tác vụ hết hạn cũ không được giải phóng lại giữ chỗ hoặc hủy phần đã chấp nhận |
| Y | 400.000 một lần | Không được phục hồi tự động | Không lấy hàng của khách khác; lập nghĩa vụ hoàn toàn bộ 400.000, theo dõi đến kết quả cuối |

Ba tiêu chí tối thiểu: (1) lịch X không xuất hiện quyền giữ thứ hai cho cùng sản phẩm từ tác vụ hết hạn; (2) lịch Y vẫn ghi khoản thu nhưng không phát quyền giao; (3) gửi lại bằng chứng của cùng khoản thu trong cả hai lịch không tăng tiền, số lượng hoặc nghĩa vụ hoàn.

“Thu thành công” chỉ đủ để ghi nhận sự thật tiền, không khẳng định quyền hàng còn tồn tại. Hai lịch có cùng 400.000 nhưng khác quyết định hiệu lực đối với sản phẩm cuối. Nếu chỉ nhìn tiền mà bỏ lịch sử quyền, hệ thống có thể vừa lấy tiền khách cũ vừa hứa cùng sản phẩm cho hai người.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao đóng tab không đồng nghĩa với gửi yêu cầu hủy, và vì sao ngay cả nhận yêu cầu hủy cũng chưa phải hủy thành công?
2. Một khoản thu được phát hiện qua thông báo và tra cứu có cần hai dòng tiền không? Vai trò của mã sự kiện khác gì mã khoản thu?
3. Vì sao phải giữ cả thời điểm thu tại nguồn và thời điểm cửa hàng đủ bằng chứng để quyết định?
4. Đã có bằng chứng thu đúng đủ nhưng một đơn vị đang bị chặn dừng: điều kiện tiền có được vượt qua lệnh chặn đó không?
5. Vì sao phí nguồn làm số chuyển ròng thấp hơn không tự biến thành phần khách còn nợ?
6. Khác nhau thế nào giữa mở lại hồ sơ xử lý tiền của đơn đã đóng và phục hồi quyền thực hiện đơn đó?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Đóng tab chỉ kết thúc một kênh hiển thị, không phải quyết định nghiệp vụ. Yêu cầu hủy còn cần được xét trên đúng số lượng và mốc thực hiện; phải có kết luận chấp nhận cùng hiệu lực dừng/nhả quyền mới gọi là đã hủy, tránh vừa giao vừa hứa hoàn.
2. Không. Hai đường cùng chứng minh một khoản chỉ bổ sung bằng chứng; mã sự kiện định danh lần/thông tin giao, còn mã khoản thu giúp hợp nhất sự thật tiền. Ngược lại, hai khoản thu thật phải được ghi đủ dù chung đơn để không che mất tiền dư.
3. Mốc nguồn giải thích sự thật tiền và giúp đối chiếu; mốc cửa hàng biết giải thích quyết định trên quyền hàng lúc đó. Không mốc nào tự cho phép bỏ qua chính sách tại hạn hoặc lấy lại sản phẩm đã thuộc khách khác.
4. Không. Đủ tiền là một điều kiện, còn quyền hàng được đánh giá riêng. Phải giữ chặn đúng đơn vị đang tranh chấp; phần khác chỉ tiếp tục nếu chính sách cho phép và các quyền của chính phần đó vẫn hợp lệ.
5. Khoản khách trả và chi phí của người bán là hai đối tượng. Nếu nguồn xác minh đã thu đủ nghĩa vụ thì khách không thiếu chỉ vì phí; cần đối chiếu khoản thu gốc, phí và tiền chuyển cho cửa hàng riêng, không tự thêm nghĩa vụ ngoài giá đã chấp nhận.
6. Mở lại hồ sơ tiền nhằm tìm khoản thu và giải quyết quyền hoàn còn tồn tại; nó không tạo lại giữ chỗ, ưu đãi hay quyền giao. Phục hồi đơn là quyết định mua/thực hiện khác cần đủ nguồn và căn cứ riêng; trong nhánh B của bài không tự phục hồi.

</details>

## 15. Checklist nghiệm thu

- [ ] Chứng minh đóng tab, không tải trang cảm ơn và lỗi trang quay về không tự hủy đơn hoặc kết luận thu thất bại.
- [ ] Xác định được đường lấy bằng chứng độc lập với trình duyệt; thiếu thông báo có hồ sơ tra cứu, người phụ trách và mốc kiểm tra lại.
- [ ] Chỉ ghi thu khi đúng nguồn, môi trường, người bán, liên kết nghĩa vụ, ý nghĩa trạng thái, số tiền và tiền tệ theo chính sách.
- [ ] Đối chiếu cùng khoản thu qua nhiều thông báo hoặc tra cứu chỉ đóng góp tiền một lần; hai khoản thu thật vẫn được ghi đủ.
- [ ] Tải lại trang, xem đơn và gửi lại cùng yêu cầu không tạo thêm đơn, giữ hàng, lượt mã hoặc lần thu.
- [ ] Kiểm quyền tiền và hàng trên trạng thái hiện hành; khoản đủ tiền không vượt qua chặn hủy/dừng của đúng số lượng.
- [ ] Chuẩn bị hai lịch nhận thắng và hết hạn thắng; không vừa nhả vừa chuyển cùng quyền giữ, không cấp sản phẩm cuối cho hai khách.
- [ ] Tiền được biết sau hủy vẫn có liên kết và nghĩa vụ giải quyết, nhưng không tự phục hồi đơn hoặc lấy hàng của khách khác.
- [ ] Hoàn một phần dùng số thực trả từng đơn vị và chính sách phí đã chốt; không tính lại ngưỡng mã hoặc dùng giá hiện tại.
- [ ] Tách tiền dư với hoàn trả hàng theo nguyên nhân và nguồn; tổng hoàn thành công cùng phần còn chờ không vượt quyền hoàn của mỗi nguồn.
- [ ] Khôi phục sau gián đoạn tiếp tục đúng hồ sơ; yêu cầu hoàn chưa rõ được tra cứu trước, không báo đã hoàn hoặc tạo một khoản độc lập.
- [ ] Khách và hỗ trợ thấy đúng mức chắc chắn của tiền–đơn–hàng; tra cứu chỉ cho người có quyền và không lộ dữ liệu thanh toán nhạy cảm.

## 16. Bản bàn giao nên giải thích được điều gì?

Một bản phân tích đủ dùng phải cho nhóm thiết kế, kiểm thử và vận hành đi từ **thông tin đang có** tới **quyết định được phép**, không phụ thuộc khách có mở tab hay không. Với chủ đề này, sản phẩm bàn giao nên gồm bản đồ trạng thái tiền–đơn–giữ hàng, hợp đồng bằng chứng, bảng quyết định tại hạn, quy tắc nhận diện lặp và bảng đối chiếu tiền theo nguồn.

Ví dụ có số liệu cần cho thấy ít nhất một nhánh tiếp tục khi không có trang quay về và một nhánh tiền được biết sau khi đơn không còn quyền thực hiện. Nếu có trả một phần, phải giải thích được từng đồng được hoàn bằng giá đã chốt của từng dòng, thay vì lấy tổng tiền rồi chia tùy ý. Nếu có hai khoản thu thật, phải giữ cả hai và phân biệt tiền dư với nghĩa vụ mua, không che đi khoản thứ hai.

Điểm kết thúc nghiệp vụ không phải khách cuối cùng đã nhìn thấy một trang “thành công”. Điểm kết thúc là cửa hàng biết khoản tiền nào đã xảy ra, phần hàng nào còn được thực hiện và quyền lợi nào của khách đã giải quyết xong hoặc còn có người chịu trách nhiệm theo dõi. Đường quay về phục vụ trải nghiệm; bằng chứng tiền và quyền của đơn quyết định kết quả.

## 17. Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu hành vi thanh toán và câu hỏi nghiệm thu; giá, hạn giữ, quy tắc phân xử và chính sách hủy/trả của Nếp là dữ kiện giả định riêng, không suy thành chính sách bắt buộc từ nhà cung cấp.

1. [Stripe Documentation — Fulfill orders](https://docs.stripe.com/checkout/fulfillment): Tra cứu vì sao không dựa riêng vào trang quay về để thực hiện đơn, xử lý phương thức có kết quả chậm và bảo đảm một thanh toán không làm thực hiện lặp.
2. [Stripe Documentation — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu kiểm chứng nguồn, giao lại thông báo, sự kiện trùng và thứ tự không được bảo đảm; dùng để xây ca khôi phục tiền khi khách không còn trang.
3. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu khác biệt hủy và hoàn, hoàn một phần, hạn mức theo khoản thu và tình trạng hoàn chưa xong/thất bại; đối chiếu nghĩa vụ khách với kết quả đã hoàn thực tế.
