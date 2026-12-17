# Liên kết nhiều khoản thu với các phần nghĩa vụ thanh toán của đơn

> **Trọng tâm bài học:** Liên kết từng khoản thu thật với những phần nghĩa vụ không chồng lặp, rồi truy ngược nguồn tiền khi hủy hoặc trả một phần. **Nguyên tắc cốt lõi:** Tổng đầu đơn đúng chưa đủ; từng hàng nguồn và từng cột nghĩa vụ đều phải bảo toàn, còn tiền phải trả khách không được đồng thời dùng để bảo đảm giao hàng.

## Mục tiêu học tập

- Phân biệt lần thử, khoản thu, phần nghĩa vụ, phân bổ và lần hoàn bằng danh tính cùng bằng chứng của từng đối tượng.
- Tính ma trận nhiều nguồn–nhiều phần, số còn thiếu và phần thừa theo đúng chính sách và phiên đã chấp nhận.
- Kiểm chứng bất biến theo từng nguồn và từng phần, kể cả một đồng dư, hai khoản đến đồng thời và phân bổ bị gián đoạn.
- Thiết kế chuyển giá trị từ phần bị hủy sang nghĩa vụ hoàn đúng nguồn mà không tạo nợ giả hoặc hoàn chồng.
- Viết tiêu chí nghiệm thu đồng thời tiền, lượng và quyền hàng cho gửi lại, hoàn chưa rõ và sản phẩm cuối.

## 1. Một đơn đủ tổng tiền chưa chắc từng phần đã được đáp ứng đúng

Khách đặt hai hộp trà và một chiếc bình, trả một phần bằng chuyển khoản rồi trả phần còn lại bằng thẻ. Tổng tiền cửa hàng xác minh được đúng bằng tổng đơn. Sau đó khách hủy một hộp trà. Nếu chỉ lưu “đã thanh toán đủ”, nhân viên không biết hộp bị hủy được đáp ứng từ khoản thu nào, phải hoàn bao nhiêu từ mỗi nguồn, hoặc phần tiền còn lại có đủ để giao chiếc bình không. Nếu cứ chọn giao dịch mới nhất để hoàn, tổng tiền có thể đúng nhưng liên kết nguồn và hạn mức lại sai.

Một đơn có thể có nhiều lần thử thanh toán, nhiều khoản thu thật và nhiều phần nghĩa vụ. Quan hệ giữa chúng không nhất thiết là một–một. Một khoản thu 400.000 đồng có thể đáp ứng trọn một phần hàng và một phần của phần hàng khác. Ngược lại, một đơn vị hàng trị giá 270.000 đồng có thể được đáp ứng bởi 130.000 từ chuyển khoản và 140.000 từ thẻ. Phần liên kết ấy cần có căn cứ, chính sách và lịch sử, không được suy lại tùy ý mỗi lần xem đơn.

Bài học tập trung vào **phân bổ khoản thu cho nghĩa vụ đã được chấp nhận**, không dạy lại quy trình BA cơ bản và không coi phân bổ tiền là cơ chế giữ tồn. Đích bàn giao là một hồ sơ trả lời được: tiền nào có thật, đang đáp ứng phần nào, phần nào còn thiếu, phần nào phải trả lại, và tác động nào đã được thực hiện. Mọi số tiền trong các ca mặc định là VND, không có thuế, phí nguồn, tranh chấp hoặc điều chỉnh khác nếu không được nêu riêng.

## 2. Phân biệt sáu đối tượng trước khi nối các mã với nhau

### 2.1. Nghĩa vụ bán, lần thử và khoản thu không phải cùng một hồ sơ

| Đối tượng | Câu hỏi nó trả lời | Không được suy ra chỉ từ đối tượng ấy |
|---|---|---|
| Đơn và phiên giá đã chấp nhận | Khách mua phần hàng nào, giá và điều kiện nào đã chốt? | Đã thu tiền hoặc nguồn hàng còn hợp lệ |
| Phần nghĩa vụ thanh toán | Một phần giá trị cụ thể của đơn cần được đáp ứng bao nhiêu? | Đã có riêng một giao dịch cho phần ấy |
| Lần thử thanh toán | Cửa hàng/khách đã bắt đầu quá trình trả tiền nào? | Quá trình đã thu tiền thành công |
| Khoản thu thật | Nguồn có bằng chứng đã thu giá trị nào, tiền tệ nào, cho ai? | Toàn bộ khoản đó được giữ để thực hiện đơn |
| Phân bổ khoản thu | Bao nhiêu tiền của khoản thu đang đáp ứng phần nghĩa vụ nào? | Đã giao hàng hoặc đã hoàn tiền |
| Nghĩa vụ hoàn và lần thực hiện hoàn | Vì sao phải trả lại, từ nguồn nào, đã xử lý tới đâu? | Khách đã nhận tiền chỉ vì lệnh hoàn được gửi |

Một lần thử có thể chưa rõ kết quả. Một kết quả giữ hạn mức có thể chưa phải khoản thu. Một khoản thu có thể được phát hiện qua thông báo, tra cứu và đối soát nhưng vẫn chỉ là một sự thật tiền. Một đơn cũng có thể có hai khoản thu thật khác nhau cùng số tiền; không được gộp khoản thứ hai chỉ vì mã đơn giống nhau.

### 2.2. Tên “thanh toán” cần được dùng đúng phạm vi

Trong bản phân tích, nên viết “khoản thu C2 thành công 530.000” hoặc “phần nghĩa vụ K-B được đáp ứng 360.000” thay vì dùng một nhãn “payment success” cho cả hai. Nhãn chung làm ba quyết định bị trộn:

1. Có đủ căn cứ ghi nhận khoản tiền hay chưa?
2. Khoản tiền đó đã được phân bổ cho nghĩa vụ nào, bao nhiêu?
3. Phần hàng tương ứng có được thực hiện vào thời điểm hiện tại hay không?

Một kết quả “đủ tiền” ở câu 2 không được bỏ qua câu 3. Hàng có thể đã hủy, hết quyền giữ, đang chờ dừng hoặc đã bàn giao. Ngược lại, hàng còn giữ không chứng minh lần thu đang chờ đã thành công.

### 2.3. Phân biệt giảm giá với nguồn đáp ứng nghĩa vụ

Giảm giá toàn đơn làm giảm số phải trả; khoản thu làm đáp ứng số phải trả còn tồn tại. Nếu một dòng sau phân bổ ưu đãi là 270.000, không được vừa trừ thêm phần giảm khi gán tiền vừa ghi phần giảm như một khoản khách đã trả. Khi đơn dùng điểm hoặc số dư, cần chốt bản chất theo chính sách trước khi đưa vào mô hình: đó là thành phần giảm nghĩa vụ hay nguồn đáp ứng nghĩa vụ. Bài này chỉ đưa vào sổ khoản thu những nguồn đã được xác định rõ là giá trị dùng đáp ứng nghĩa vụ, không tự quy mọi quyền khuyến mãi thành tiền có thể hoàn.

## 3. Chọn các phần nghĩa vụ không chồng lặp

### 3.1. Một giá trị chỉ có một chỗ trong tổng nghĩa vụ

Có thể tổ chức phần nghĩa vụ theo dòng, đơn vị, nhóm giao hoặc thành phần phí. Tuy nhiên, các phần dùng để cộng tiền phải **không chồng lặp**. Không được vừa có phần “tiền hai hộp trà 540.000” vừa cộng thêm hai phần “hộp trà thứ nhất 270.000” và “hộp trà thứ hai 270.000” vào cùng tổng.

Một cách phù hợp là dùng phần tiền ở mức đủ chi tiết cho hủy/trả, sau đó gắn các phần ấy vào nhóm giao để xem tổng. Nhóm giao là một cách nhìn có liên kết tới phần tiền gốc, không phải nghĩa vụ phát sinh thêm.

| Cấu trúc | Cách dùng đúng | Rủi ro nếu thiếu quan hệ gốc |
|---|---|---|
| Dòng có nhiều đơn vị giống nhau | Giữ số lượng, giá thực trả và quy tắc chọn phần lượng | Hủy một món nhưng trừ/hoàn cả dòng |
| Đơn vị hoặc phần lượng | Có danh tính ổn định để ghi lượng đã xử lý | Gửi lại hủy chuyển sang món thứ hai |
| Nhóm giao | Tập hợp phần nghĩa vụ gốc của lượng được giao | Dùng cùng tiền đáp ứng cả nhóm và từng dòng thêm lần nữa |
| Phí toàn đơn | Giữ thành phần riêng hoặc phân bổ theo chính sách đã chốt | Tách kiện làm nhân phí; hủy hàng làm hoàn phí sai |
| Phần đã giao | Vẫn giữ giá trị được thực hiện để đối chiếu | Tự đưa nghĩa vụ về 0 và coi mọi tiền là thừa |

Danh tính phần lượng có thể là mã tham chiếu ổn định trong đơn; không nhất thiết là số sê-ri vật lý. Điều quan trọng là lần hủy, trả hoặc gửi lại phải biết đang tác động lên cùng phần quyền hay một phần khác.

### 3.2. Giá trị hiện hành khác số khách còn nợ

Gọi `D_k` là giá trị của phần nghĩa vụ k mà cửa hàng còn được giữ để thực hiện hoặc đã thực hiện hợp lệ, sau các điều chỉnh hủy/trả được chấp nhận. Khi đã thu đủ và giao xong, `D_k` không tự bằng 0. Phần hàng khách đang giữ vẫn giải thích số tiền người bán được giữ.

Chỉ quyết định điều chỉnh hợp lệ mới đổi `D_k`, ví dụ chấp nhận hủy một đơn vị trước giao hoặc chấp nhận trả sau giao theo chính sách. Số còn thiếu là một phép tính riêng dựa trên tiền đã phân bổ. Không lấy “không còn việc giao” làm bằng chứng “không còn giá trị bán”.

### 3.3. Phần nghĩa vụ phải đi cùng phiên và chính sách

Cần biết các phần được sinh từ phiên giá nào, ưu đãi đã phân bổ ra sao, phí nào có điều kiện hoàn, và khi nào được thay đổi. Khách sửa giỏ trước chấp nhận có thể tạo phiên báo giá khác; hủy sau chấp nhận không mặc nhiên tính lại giỏ hiện tại. Khi tách một dòng để đóng gói, liên kết giá trị gốc vẫn phải còn; không tự phân bổ lại ưu đãi chỉ vì số dòng hiển thị thay đổi.

## 4. Hợp đồng phân bổ khoản thu cần chốt những gì?

### 4.1. Điều kiện để một khoản được dùng

Trước khi phân bổ, cần đủ căn cứ về nguồn, tài khoản nhận, môi trường, tiền tệ, định danh khoản thu, liên kết đơn và ý nghĩa trạng thái. Nếu chỉ biết có một số tiền vào nhưng chưa nhận diện đúng nghĩa vụ, phải giữ hồ sơ chờ xác minh; không ghép bằng số tiền giống nhau.

Những khoản sau không tự trở thành tiền có thể phân bổ:

- Lần thử chưa rõ kết quả hoặc chỉ có màn hình khách báo thành công.
- Quyền thu/giữ hạn mức nhưng chưa có khoản thu theo chính sách của phương thức.
- Khoản đã xác minh nhưng sai tiền tệ, chưa có quy tắc xử lý được phép.
- Tiền thuộc một đơn hoặc người khác chưa có căn cứ chuyển liên kết.
- Tiền đang phải trả lại hoặc đang dành cho một lần hoàn còn khả năng thực hiện.

### 4.2. Chính sách thứ tự và phạm vi

Một bản phân tích có thể gặp chính sách ưu tiên phần đến hạn trước, ưu tiên nhóm giao, phân bổ theo tỷ trọng, hoặc theo chỉ định đã được chấp nhận. Không có một thứ tự mặc định luôn đúng. Phải chốt ít nhất:

1. Khoản thu nào đủ điều kiện tham gia, và phần giá trị nào còn dùng được?
2. Những phần nghĩa vụ nào được nhận tiền, theo phiên hiện hành nào?
3. Có cho một khoản đáp ứng nhiều phần và một phần nhận nhiều khoản không?
4. Khi thiếu tiền, dùng thứ tự hay tỷ trọng nào; phần dư làm tròn thuộc phần nào?
5. Nếu nhiều khoản đến đồng thời, quyết định phân bổ có hiệu lực được chọn thế nào?
6. Khi hủy/trả, gỡ phần phân bổ nào và phát sinh nghĩa vụ trả lại theo nguồn nào?
7. Khi cần phân bổ lại, ai có quyền, cần điều kiện gì và lưu vết ra sao?
8. Tiền dư hoặc chưa xác định được xử lý và theo dõi đến khi nào?

Thứ tự của bản tin không tự là thứ tự ưu tiên nghiệp vụ. Nếu chính sách dùng thứ tự chốt phân bổ, phải lưu thứ tự ấy. Nếu dùng thời điểm thu tại nguồn, phải nêu cách xử lý khi một khoản có mốc nguồn sớm được biết muộn; không âm thầm đổi mọi nguồn hoàn đã chốt.

### 4.3. Hai chính sách có thể cùng đúng tổng nhưng khác nguồn hoàn

Đơn độc lập cần 600.000, gồm K1 = 300.000 và K2 = 300.000. Có hai khoản thật C-A = 200.000, C-B = 400.000.

| Chính sách minh họa | A → K1 | A → K2 | B → K1 | B → K2 | Tổng từng phần |
|---|---:|---:|---:|---:|---|
| Điền theo thứ tự K1 rồi K2 | 200.000 | 0 | 100.000 | 300.000 | K1 = 300.000; K2 = 300.000 |
| Chia mỗi nguồn theo tỷ trọng hai phần bằng nhau | 100.000 | 100.000 | 200.000 | 200.000 | K1 = 300.000; K2 = 300.000 |

Nếu hủy K1 và chính sách hoàn bám theo phân bổ đã chốt, phương án thứ nhất tạo quyền hoàn 200.000 từ A và 100.000 từ B; phương án thứ hai tạo 100.000 từ A và 200.000 từ B. Tổng đều là 300.000 nhưng không thể đổi qua lại tùy nguồn nào thuận tiện sau sự kiện. Cần chọn và xác nhận chính sách đủ khả năng thực hiện, không chỉ kiểm tổng tiền.

## 5. Ma trận tiền: vừa đối chiếu theo khoản thu vừa theo phần nghĩa vụ

### 5.1. Phạm vi và ký hiệu

Mô hình dưới đây dùng cho các ca không có tranh chấp, đảo thu, chuyển đổi tiền tệ, phí nguồn hoặc công nợ đặc biệt. Các nghiệp vụ ấy nếu xuất hiện cần thành phần riêng, không được nhét vào chênh lệch không rõ lý do.

- `C_g`: tổng giá trị đã thu thật của khoản/nguồn g trong phạm vi ca.
- `F_g`: số đã hoàn thành công từ chính nguồn g.
- `P_gk`: số của nguồn g hiện đang đáp ứng phần nghĩa vụ k.
- `Q_g`: nghĩa vụ phải trả lại từ nguồn g nhưng chưa hoàn thành, gồm cả phần chưa gửi và phần đang xử lý.
- `X_g`: giá trị còn chưa được phân loại/phân bổ cuối cùng, có người phụ trách xác minh; chưa được coi là tiền đáp ứng đơn.
- `B_g`: phần của `Q_g` đã dành cho các lần hoàn còn khả năng có hiệu lực; **là tập con, không cộng thêm lần nữa vào tổng tiền**.

Trong mô hình này, mỗi đồng đã thu phải thuộc đúng một nhóm giá trị hiện hành:

```text
C_g = F_g + tổng_k(P_gk) + Q_g + X_g

Đáp ứng của phần k: A_k = tổng_g(P_gk)
Còn thiếu của phần k: U_k = max(0, D_k - A_k)

0 ≤ A_k ≤ D_k
0 ≤ B_g ≤ Q_g
```

Nếu một phần đã được đáp ứng đầy đủ rồi khoản khác tới, không làm `A_k` vượt `D_k` để “giữ tiền cho dễ nhìn”. Phải phân loại phần còn lại theo chính sách: tiền thừa phải trả lại thì vào `Q_g`; phần chưa đủ căn cứ kết luận thì vào `X_g`. X không phải ngân sách tự do để giao thêm hàng hoặc mở hoàn theo suy đoán.

### 5.2. Cách đọc hàng và cột

**Đọc theo hàng khoản thu:** một nguồn không được dùng cùng một giá trị vừa đáp ứng đơn, vừa phải trả lại, vừa còn chưa xác định. Sau hoàn thành công, giá trị chuyển từ Q sang F; khoản thu lịch sử C không bị xóa.

**Đọc theo cột nghĩa vụ:** nhiều nguồn có thể cùng đáp ứng một phần, nhưng tổng không vượt giá trị hiện hành được giữ. Phải nhìn cả các nguồn khác và điều chỉnh đang có, không để mỗi tác vụ tự thấy “phần này còn thiếu” rồi cùng điền đủ.

**Đọc theo toàn đơn:** tổng các phần không chồng lặp bằng tổng nghĩa vụ hiện hành. Cộng đúng tổng đầu đơn chưa đủ; ma trận còn phải đúng từng nguồn và từng phần. Một lỗi gán thừa 50.000 ở dòng A và thiếu 50.000 ở dòng B có thể che nhau khi chỉ nhìn tổng.

### 5.3. Điều chỉnh khi hủy một phần

Khi hủy được chấp nhận làm D của một phần giảm, cần xử lý phần P không còn căn cứ được giữ. Trong chính sách bám theo nguồn của bài:

1. Xác định đúng phần lượng bị hủy và giá thực trả đã chốt.
2. Giảm D của chính phần ấy; không giảm cả dòng nếu chỉ hủy một đơn vị.
3. Chuyển các P tương ứng thành Q của từng nguồn; không xóa C.
4. Giữ mọi B hiện có cho đến kết luận của lần hoàn; không phát hành thêm trên phần đang được dành.
5. Phần P còn hợp lệ vẫn được đối chiếu với D còn lại để xét điều kiện tiền.

Nếu trước đó đã có hoàn, hoặc việc hủy chỉ là một yêu cầu chưa được chấp nhận, không được áp nguyên thao tác trên như đã phát sinh quyền mới. Mọi công thức phải gắn với sự kiện có hiệu lực và phần chưa xử lý.

## 6. Bộ dữ kiện xuyên suốt: đơn MOC-2605 có hai nguồn trả tiền

### 6.1. Giá và phần nghĩa vụ đã chấp nhận

Cửa hàng Mộc chấp nhận đơn `MOC-2605`, thanh toán trả trước. Giảm 100.000 đã phân bổ theo tỷ trọng tiền hàng. Mọi giá dưới đây là dữ kiện học tập, không cộng thêm thuế hoặc phí khác.

| Thành phần | Trước giảm | Giảm đã chốt | Giá thực trả |
|---|---:|---:|---:|
| L-A: 2 hộp trà, 300.000/hộp | 600.000 | 60.000 | 540.000, tức 270.000/hộp |
| L-B: 1 bình | 400.000 | 40.000 | 360.000 |
| Phí giao toàn đơn | 30.000 | 0 | 30.000 |
| Tổng | 1.030.000 | 100.000 | **930.000** |

Các phần không chồng lặp: K-A1 = 270.000, K-A2 = 270.000, K-B = 360.000, K-S = 30.000. K-A1/K-A2 là hai phần lượng ổn định của dòng trà, không đòi sản phẩm vật lý có số sê-ri. Hai nhóm giao dùng các phần này: G1 gồm K-A1 và K-A2; G2 gồm K-B và K-S. Tổng G1 + G2 vẫn là 930.000, không cộng thêm lần nữa cùng các K.

Chính sách riêng của ca:

- Giữ chỗ đủ 2 trà và 1 bình, còn hiệu lực; bình là sản phẩm cuối, không có quyền giữ khác.
- Cho trả nhiều lần, nhưng trước bàn giao từng nhóm phải thu và phân bổ đủ các phần của nhóm; vẫn phải kiểm quyền hàng hiện hành.
- Khoản đầu đã chốt phân bổ được điền theo thứ tự K-A1, K-A2, K-B, K-S. Khoản sau chỉ điền vào phần còn thiếu hiện hành.
- C1 là khoản chuyển khoản đã xác minh 400.000; C2 là khoản thu thẻ đã xác minh 530.000. Mỗi khoản có định danh nguồn, tài khoản, tiền tệ và liên kết đúng đơn.
- Trước khi kho nhận, hủy một hộp trà được chấp nhận thì giữ giá 270.000/hộp, không xét lại ưu đãi; phí giao vẫn 30.000 khi còn giao phần khác.
- Hoàn cho phần hủy bám theo P đã chốt của chính phần ấy. Hai phương thức trong ca được giả định hỗ trợ hoàn từng phần theo kế hoạch đã chọn; không suy điều này cho mọi phương thức thật.
- Không có quyền thu, khoản thu, hoàn hoặc điều chỉnh nào khác ngoài từng nhánh được chỉ rõ.

### 6.2. Ma trận sau hai khoản thu

| Khoản thu | K-A1 | K-A2 | K-B | K-S | Tổng P | Q | X | F |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C1 = 400.000 | 270.000 | 130.000 | 0 | 0 | 400.000 | 0 | 0 | 0 |
| C2 = 530.000 | 0 | 140.000 | 360.000 | 30.000 | 530.000 | 0 | 0 | 0 |
| Tổng đáp ứng | 270.000 | 270.000 | 360.000 | 30.000 | **930.000** | 0 | 0 | 0 |
| D hiện hành | 270.000 | 270.000 | 360.000 | 30.000 | **930.000** | Không áp dụng | Không áp dụng | Không áp dụng |

C1 không phải khoản thu riêng cho cả G1, vì 400.000 chưa đủ 540.000. C2 cũng không chỉ thuộc chiếc bình: 140.000 của nó đã đáp ứng phần còn thiếu của K-A2. Chính quan hệ nhiều–nhiều này quyết định nguồn hoàn nếu hủy A2.

## 7. Từ tiếp nhận khoản thu đến một phân bổ có hiệu lực

### 7.1. Luồng quyết định nghiệp vụ

Một luồng bàn giao có thể diễn đạt bằng các cửa sau:

1. **Nhận diện sự thật tiền:** xác minh đúng nguồn, loại nghiệp vụ, khoản thu, tiền tệ, số tiền và liên kết.
2. **Đối chiếu tính duy nhất:** khoản đã có chỉ bổ sung bằng chứng hoặc xử lý phần việc hợp lệ còn thiếu; khoản thật khác phải ghi đủ dù chung đơn.
3. **Đọc nghĩa vụ và phân bổ hiện hành:** dùng đúng phiên, phần hủy/trả đã được chấp nhận, hoàn đã xong và hoàn đang chờ.
4. **Xác định giá trị còn được dùng:** không dùng F, Q, X hoặc tiền của nguồn khác; chỉ chốt sau khi giải quyết điều kiện liên quan.
5. **Áp chính sách vào phần còn thiếu:** tạo kết quả liên kết rõ từng P, giới hạn theo hàng và cột.
6. **Phân loại phần dư:** xác định Q nếu phải trả lại hoặc X nếu còn chờ căn cứ; không giấu bằng cách tăng nghĩa vụ.
7. **Đánh giá điều kiện thực hiện riêng:** chỉ phần tiền đã đáp ứng mới qua được cửa tiền; quyền hàng, chặn hủy và lượng chưa giao vẫn kiểm riêng.
8. **Lưu quyết định và thông tin khách:** có tham chiếu, lý do, phiên và dấu vết để gửi lại trả cùng kết quả.

Phân bổ được tính thử chưa phải kết quả có hiệu lực. Nếu trong lúc chờ chốt đã có một khoản khác, hủy hàng hoặc lần hoàn mới, cần đánh giá lại trên hiện trạng. Bản phân tích phải yêu cầu một kết quả nhất quán, không chỉ ghi “có kiểm tra trước đó”.

Luồng dưới đây diễn tả kết quả nghiệp vụ cần đạt; không chỉ định công nghệ khóa hay cấu trúc lưu trữ.

```mermaid
flowchart TD
    A["Nhận bằng chứng khoản thu"] --> B{"Đủ căn cứ nguồn, danh tính và liên kết?"}
    B -->|Chưa| C["Giữ hồ sơ xác minh; chưa gán cho nghĩa vụ ứng viên"]
    B -->|Đủ| D{"Khoản thu thật đã được ghi?"}
    D -->|Rồi| E["Bổ sung bằng chứng; chỉ tiếp tục phần việc còn thiếu"]
    D -->|Chưa| F["Ghi khoản thu một lần"]
    E --> G["Đọc phiên nghĩa vụ và phân bổ hiện hành"]
    F --> G
    G --> H["Áp chính sách vào phần thiếu và xử lý phần dư ổn định"]
    H --> I{"Từng hàng nguồn và cột nghĩa vụ đều hợp lệ?"}
    I -->|Không| J["Dừng chốt; đối chiếu phạm vi hoặc quyết định cạnh tranh"]
    I -->|Có| K["Chốt một kết quả phân bổ có hiệu lực"]
    K --> L["Phân loại tiền thừa phải trả và phần chưa rõ riêng"]
    L --> M["Kiểm điều kiện tiền và quyền hàng trước bàn giao"]
    M --> N{"Có hủy hoặc trả được chấp nhận?"}
    N -->|Không| R["Giữ liên kết và lịch sử; không tự xóa giá trị sau giao"]
    N -->|Có| O["Chuyển đúng P của phần lượng sang Q theo từng nguồn"]
    O --> P["Đối chiếu B đã dành; tra lần hoàn còn khả năng tác động"]
    P --> Q["Chỉ kết quả hoàn thành công mới chuyển Q sang F"]
```

Ở K, một lần kiểm trước đó không thay kết quả chốt nhất quán trên hiện trạng. Ở P, B là phần của Q chứ không phải quyền hoàn thứ hai; nếu chỉ còn tiền chưa rõ thì không được đi tắt sang phát hoàn hoặc mở giao.

### 7.2. Đủ tiền cấp nhóm không cho phép dùng tiền hai lần

Sau C1, K-A1 đủ 270.000 nhưng K-A2 thiếu 140.000; G1 chỉ có 400.000/540.000. Chính sách ca yêu cầu đủ tiền cả nhóm, nên chưa bàn giao G1. Không tự giao một hộp chỉ vì K-A1 đủ nếu chưa có quyết định tách nhóm được phép. G2 cũng chưa có tiền.

Sau C2, G1 đủ 540.000 và G2 đủ 390.000. Mỗi nhóm được xét bàn giao khi quyền hàng hợp lệ; không lấy lại 400.000 của C1 để chứng minh G2 đủ một lần nữa. Nếu cần thay đổi nhóm giao, phải giữ quan hệ về phần nghĩa vụ gốc và điều kiện phí, không tạo một tổng mới song song.

### 7.3. Tiền đủ không chiếm quyền sản phẩm cuối

Nếu ở một nhánh khác bình đã được giải phóng hợp lệ và thuộc quyền khách khác trước khi có kết quả C2, phải ghi C2 nhưng không cấp lại bình cho MOC-2605. Quyết định hủy, chờ theo thỏa thuận hoặc xử lý thiếu hàng cần căn cứ riêng. Không để ma trận P làm một loại “giữ tồn bằng tiền” vượt qua quyền của người mua sau.

## 8. Ví dụ hoàn chỉnh: hủy một phần được đáp ứng bởi hai khoản thu

### 8.1. Nhật ký chính

Dùng đúng chính sách và dữ kiện MOC-2605. Kho chưa nhận hàng khi khách yêu cầu hủy K-A2; K-A1, K-B và K-S còn hiệu lực. Các bước dưới đây tạo một chuỗi liên tiếp, không cộng với nhánh ngoại lệ ở mục 10.

| Mốc | Sự kiện có bằng chứng | Kết quả nghĩa vụ và phân bổ | Kết quả hàng/thông tin khách |
|---|---|---|---|
| M0 | Chấp nhận giá và giữ đủ hàng | D = 930.000, chưa thu | Một đơn, giữ 2 trà và 1 bình; chưa bàn giao trả trước |
| M1 | C1 xác minh thu 400.000 | P(C1, K-A1) = 270.000, P(C1, K-A2) = 130.000; thiếu toàn đơn 530.000 | Báo đã ghi nhận một phần; chưa đủ G1 hoặc G2 |
| M2 | T2 đã gửi cho 530.000 nhưng kết quả chưa rõ | Chưa ghi C2, không tăng P từ T2 | Theo dõi cùng lần thử; chưa mời trả lại 930.000 |
| M3 | Nguồn xác nhận C2 thu 530.000 | Ghi C2; điền A2 140.000, B 360.000, S 30.000 | Hai nhóm qua cửa tiền; vẫn kiểm quyền trước giao |
| M4 | C1/C2 được báo lại qua kênh khác | C và P không tăng; giữ đúng ma trận | Không tạo đơn, giữ bình hoặc lệnh giao mới |
| M5 | Chấp nhận hủy K-A2 trước kho | D-A2 = 0; chuyển 130.000 của C1 và 140.000 của C2 sang Q | Hủy đúng một trà; nhả một quyền giữ trà một lần |
| M6 | Gửi R1 130.000 từ C1, R2 140.000 từ C2 | B1 = 130.000, B2 = 140.000; F vẫn 0 | Báo hoàn 270.000 đang xử lý; không báo đã về khách |
| M7 | R1 hoàn thành, R2 chưa rõ | F1 = 130.000, Q1 = 0; Q2 = B2 = 140.000 | Một phần hoàn xong, phần còn lại tiếp tục theo dõi |
| M8 | Kho kiểm quyền rồi giao K-A1 và K-B; phí theo ca được giữ | P còn 660.000 đáp ứng D còn 660.000 | Chỉ giao 1 trà và 1 bình; không giao trà đã hủy |
| M9 | R2 hoàn thành, sau đó các tin thu/hoàn tới lặp | Tổng C = 930.000, F = 270.000, Q = 0, P = 660.000 | Không hoàn, hủy hoặc giao thêm; kết quả nhất quán |

Không có quan hệ “R2 chưa hoàn xong thì 140.000 ấy vẫn trả cho bình”. Từ M5, 140.000 đã thuộc Q2; phần P2 còn lại 390.000 mới là tiền đáp ứng bình và phí. Hai nhóm tiền ấy không được dùng thay nhau trong quyết định bàn giao.

### 8.2. Ma trận tại M5, trước khi hoàn

| Nguồn | P-A1 | P-A2 | P-B | P-S | Tổng P | Q | X | F | Kiểm theo nguồn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| C1 | 270.000 | 0 | 0 | 0 | 270.000 | 130.000 | 0 | 0 | 400.000 = 270.000 + 130.000 |
| C2 | 0 | 0 | 360.000 | 30.000 | 390.000 | 140.000 | 0 | 0 | 530.000 = 390.000 + 140.000 |
| Tổng | 270.000 | 0 | 360.000 | 30.000 | **660.000** | **270.000** | 0 | 0 | 930.000 = 660.000 + 270.000 |

D còn lại bằng 270.000 + 360.000 + 30.000 = 660.000. Việc hủy K-A2 không mở nợ mới cho K-A1 hoặc chuyển giảm của món hủy sang bình. Phí không hoàn trong nhánh vẫn giao hàng còn lại vì chính sách của ca đã chốt như vậy.

### 8.3. Sổ nguồn tại M7 và M9

| Mốc/nguồn | C | F | P | Q | B trong Q | X |
|---|---:|---:|---:|---:|---:|---:|
| M7, C1 | 400.000 | 130.000 | 270.000 | 0 | 0 | 0 |
| M7, C2 | 530.000 | 0 | 390.000 | 140.000 | 140.000 | 0 |
| M9, C1 | 400.000 | 130.000 | 270.000 | 0 | 0 | 0 |
| M9, C2 | 530.000 | 140.000 | 390.000 | 0 | 0 | 0 |

Tại M7, tiền ròng thực tế `C - F = 800.000`, nhưng phần được giữ đáp ứng đơn chỉ là 660.000; 140.000 vẫn phải trả lại. Tại M9, tiền ròng bằng 660.000, khớp phần hàng và phí được giữ. Không dùng 800.000 ở M7 để cho rằng dư 140.000 có thể mua thêm hoặc thay thế một khoản thu mới.

### 8.4. Vì sao chọn các liên kết này?

1. **Giữ nghĩa vụ theo phần lượng:** chỉ K-A2 bị hủy nên quyền K-A1 không bị mất. Gửi lại M5 không chuyển thành yêu cầu hủy hộp thứ hai.
2. **Cho một phần nhận nhiều khoản:** 270.000 của A2 gồm 130.000 từ C1 và 140.000 từ C2. Bảng nguồn giải thích được hai lần hoàn, không phải hai quyền hoàn 270.000.
3. **Tách giá trị được giữ với tiền chưa hoàn:** tại M7 vẫn giao được phần hợp lệ theo chính sách dù R2 chưa xong, vì 660.000 P đã độc lập với 140.000 Q2.
4. **Giữ lịch sử thu và hoàn:** C1/C2 không đổi thành thất bại sau hủy. R1/R2 là nghiệp vụ mới có tiến độ riêng, giúp không tạo nợ giả hoặc hoàn vượt.
5. **Tách tiền với quyền hàng:** M8 vẫn kiểm lượng chưa hủy và chưa giao; tổng đã thu đủ không khôi phục K-A2 hoặc tạo chiếc bình thứ hai.

### 8.5. Nhánh biên thay thế: đơn dừng trước khi biết C2

Nếu sau M2 quyết định hủy toàn bộ đã thắng hợp lệ và bình cuối được cấp cho khách khác, không chạy tiếp M3–M9 như ca giao phần còn lại. Theo nhánh hoàn cả phí, D/P đều bằng 0; C1 400.000 và C2 530.000 được ghi đúng một lần, tạo tổng quyền trả 930.000 theo hai nguồn khi chưa hoàn gì. Phải trừ phần đã hoàn hoặc đã dành trước khi mở thêm, không cộng quyền 270.000 của nhánh chỉ hủy A2 vào nhánh này. Mục 10.3 diễn giải hồ sơ ấy; tiền đến không phục hồi quyền bình của đơn cũ.

## 9. Làm tròn, thu từng phần và phân bổ lại

### 9.1. Phần dư phải ổn định theo phiên

Đơn độc lập có K10 = 101, K20 = 101, K30 = 101 đồng; tổng 303. Nguồn A thu 100. Chính sách minh họa chia theo tỷ trọng phần còn thiếu, lấy phần nguyên trước rồi cấp từng đồng dư theo phần lẻ; khi hòa dùng mã phần tăng dần.

Lần A cho kết quả K10 = 34, K20 = 33, K30 = 33. Tổng đúng 100. Các phần còn thiếu lần lượt 67, 68, 68. Nguồn B thu tiếp 203 thì điền đúng 67, 68, 68, mỗi phần đạt 101.

| Nguồn | K10 | K20 | K30 | Tổng |
|---|---:|---:|---:|---:|
| A | 34 | 33 | 33 | 100 |
| B | 67 | 68 | 68 | 203 |
| Tổng | 101 | 101 | 101 | 303 |

Nếu lại chia B theo ba trọng số gốc bằng nhau rồi cấp phần dư từ K10, có thể tạo 68, 68, 67; khi cộng A, K10 thành 102 và K30 chỉ 100. Tổng vẫn 303 nhưng một cột vượt nghĩa vụ. Bởi vậy phải chốt cơ sở cho từng lần phân bổ và kiểm trần theo phần còn thiếu, không chỉ kiểm tổng.

Hủy K10 sau chốt, với chính sách hoàn bám phân bổ, cần 34 từ A và 67 từ B, tổng 101. Không làm tròn lại A thành 33 ở thời điểm hoàn hoặc chuyển đồng dư sang phần đang hiển thị đầu tiên. Nếu cho hủy nhiều lần theo số lượng, cần quy tắc lũy kế hoặc danh tính đơn vị tương đương để trả hết không lệch tổng.

### 9.2. Khi nào được đổi phân bổ?

Phân bổ lại có thể cần khi phát hiện gán nhầm phần, khách chấp nhận điều chỉnh đơn hoặc chính sách cho phép đổi nguồn bảo đảm. Nhưng “đổi cách nhìn báo cáo” không đủ để đổi nguồn hoàn. Một quyết định phân bổ lại cần:

- Lý do và phạm vi được phép, người có thẩm quyền, phiên hiện tại.
- Chứng minh tiền nguồn mới đủ và không đang dành cho nghĩa vụ hoàn khác.
- Chứng minh không làm thiếu phần đã có cam kết thực hiện hoặc cấp hai quyền trên cùng tiền.
- Quan hệ thay thế/điều chỉnh với phân bổ trước, không sửa lịch sử như chưa từng xảy ra.
- Xử lý các lần hoàn đang chờ hoặc chưa rõ trước khi lấy lại chính phần tiền đó.
- Thông tin và sự chấp nhận cần thiết nếu thay đổi tác động tới cách trả lại tiền hoặc quyền đã cam kết với khách.

Trong ca chính không có quyết định phân bổ lại. Do đó không được chuyển 130.000 hoàn từ C1 sang C2 chỉ vì C2 thuận tiện hơn. Nếu thực tế một nguồn không cho hoàn theo kế hoạch, đó là ngoại lệ cần giải quyết có căn cứ, không phải quyền tự chuyển tiền cho bất kỳ tài khoản khách đưa.

### 9.3. Không dùng phân bổ lại để che tiền thật thứ hai

Hai khoản thu thật có thể làm dư tiền. Không tạo thêm phần nghĩa vụ giả, tăng phí hoặc đổi số lượng để dùng hết. Ghi đủ C, xác định phần được giữ theo đơn hiện hành và chuyển phần phải trả lại vào Q theo nguồn. Nếu muốn mua thêm, đó là quyết định mua được chấp nhận riêng, có kiểm giá, tồn và quan hệ tiền được phép; không phải tác dụng phụ của phân bổ.

## 10. Các nhánh ngoại lệ không được cộng vào chuỗi chính

### 10.1. Khoản thu thật thứ ba đến khi đang hoàn một phần

Nhánh này bắt đầu tại M6, thay thế các bước M7–M9. Ngoài C1/C2, nguồn xác minh có C3 chuyển khoản thật 930.000 cho cùng đơn. C1/C2 đã đáp ứng đủ D còn 660.000 và đã có Q1 = 130.000, Q2 = 140.000. Chính sách giữ phân bổ hiện hữu, toàn bộ C3 là tiền thừa phải trả lại.

```text
Tổng thu thật:               1.860.000
P đáp ứng phần còn thực hiện:  660.000
Q từ hủy A2, nguồn C1:         130.000
Q từ hủy A2, nguồn C2:         140.000
Q thu thừa, nguồn C3:          930.000
Tổng Q chưa hoàn:           1.200.000
F hiện tại:                         0
X hiện tại:                         0
```

Có ba nguồn phải xử lý, nhưng chỉ một quyền hủy A2 trị giá 270.000 và một quyền nhận lại tiền thừa 930.000. Không tạo ba đơn, không giữ thêm bình và không hoàn 1.200.000 từ riêng C2 chỉ có 530.000. Các B1/B2 đã có vẫn là phần của Q1/Q2, không cộng thêm 270.000 vào tổng Q.

Nếu C3 chỉ là bản tin mới của C1 hoặc C2, không áp nhánh này; C vẫn 930.000. Phân loại danh tính xảy ra trước khi kết luận tiền thừa.

### 10.2. Chỉ mới giữ hạn mức cho T2

Thay thế M3: nguồn chỉ cho biết có quyền thu 530.000, chưa thu thành công. Không ghi C2 và không điền ma trận như 6.2. C1 vẫn đáp ứng 400.000; phần còn thiếu 530.000. Cửa giao trả trước của ca chưa đạt cho cả G1/G2. Nếu hủy A2 lúc này, phần thu thật 130.000 của C1 gắn A2 có quyền xử lý theo quyết định hủy; phần 140.000 chưa thu không được biến thành một khoản hoàn thật. Quyền thu còn lại xử lý riêng theo phạm vi phương thức.

### 10.3. Toàn bộ đơn đã hủy trước khi C2 được biết

Thay thế chuỗi chính: C1 đã thu 400.000; sau đó quyết định hủy toàn bộ hợp lệ chốt trước khi có bằng chứng C2, toàn bộ quyền hàng đã nhả. Chính sách nhánh hoàn cả phí, không giữ khoản nào. Khi C2 530.000 được xác minh sau đó, D = 0, tổng C = 930.000, P phải bằng 0; Q theo C1 là 400.000 và theo C2 là 530.000 nếu chưa hoàn gì.

Nếu R1 cho một phần đã được gửi trước đó, phải đối chiếu F/B hiện có để chỉ mở phần chưa dành còn lại, không lập thêm hoàn toàn bộ 930.000 chồng lên. Không dùng tiền có mốc nguồn sớm để âm thầm phục hồi đơn hoặc giành bình đã cấp cho khách khác.

### 10.4. Không tìm thấy đơn hoặc sai tiền tệ

Một khoản 930.000 không tự thuộc MOC-2605 chỉ vì khớp tổng. Thiếu liên kết phải giữ X và tra đúng nguồn, người hưởng, mã tham chiếu cùng bằng chứng có quyền truy cập. Không cho giao hoặc hoàn theo lời chỉ dẫn chưa được xác minh. Khoản khác tiền tệ cũng không được cộng như cùng VND; cần chính sách và căn cứ xử lý riêng. Hồ sơ chờ có người phụ trách và mốc kiểm, không phải cách treo tiền vô thời hạn.

## 11. Gửi lại, đồng thời và khôi phục sau gián đoạn

### 11.1. Các loại danh tính bảo vệ những tác động khác nhau

| Danh tính cần giữ | Tác động được bảo vệ | Ví dụ cần phân biệt |
|---|---|---|
| Yêu cầu mua/điều chỉnh và nội dung đã chấp nhận | Không thêm đơn, lượng hủy hoặc lần dùng mã | Cùng yêu cầu hủy A2 không hủy tiếp A1 |
| Khoản thu thật trong phạm vi nguồn | Không tăng C theo số thông báo | C2 qua tra cứu và callback chỉ cộng 530.000 một lần |
| Quyết định phân bổ hoặc điều chỉnh | Không dùng lại cùng tiền cho hai phần | C2 không vừa điền 140.000 cho A2 vừa điền cùng 140.000 cho B |
| Nghĩa vụ hoàn và lần thực hiện | Không nhân quyền hoàn hoặc phát hai lần chưa rõ | R2 chưa rõ vẫn theo dõi cùng 140.000, không tự mở R2-new |
| Quyết định/bằng chứng bàn giao | Không giao thêm từ cùng kết quả tiền | Một phần đã giao không quay lại thành chưa giao khi tin cũ đến |

Cùng mã nhưng khác số tiền, tiền tệ hoặc nội dung không phải bản gửi lại hợp lệ. Cần giữ hồ sơ đã tiếp nhận, trả xung đột hoặc mở thay đổi đúng thẩm quyền; không ghi đè để khỏi xử lý trạng thái khó.

### 11.2. Hai khoản cùng tới khi nghĩa vụ còn thiếu

Giả sử phần còn thiếu là 530.000, hai khoản thật D1 và D2 mỗi khoản 530.000 được phát hiện đồng thời. Bản đặc tả không được dừng ở “mỗi lần kiểm phần còn thiếu trước khi gán”. Cả hai có thể đọc cùng số thiếu rồi cùng phân bổ nếu không có một kết quả chốt chung.

Kết quả bắt buộc của chính sách là chỉ 530.000 đáp ứng phần thiếu, khoản còn lại được phân loại đầy đủ theo nguồn và trách nhiệm trả lại. Tổng C vẫn 1.060.000 cho hai khoản; không bỏ khoản thua quyết định như một bản tin trùng. Phần hàng không nhân đôi. BA không cần chọn công nghệ khóa, nhưng phải giao tiêu chí một kết quả có hiệu lực và yêu cầu bằng chứng chứng minh điều đó.

### 11.3. Thu đã ghi nhưng phân bổ chưa xong

Nếu C2 đã được ghi sau xác minh nhưng phân bổ bị gián đoạn, phần giá trị chưa phân loại cần xuất hiện trong X hoặc hồ sơ tương đương theo mô hình đã chốt. Khi tin C2 tới lại, không tăng C2 thêm 530.000; tiếp tục chính phần việc thiếu sau khi đọc D/P/Q hiện hành. Nếu trong lúc đó A2 đã hủy, không phát lại phân bổ dự kiến cũ cho A2.

Ngược lại, nếu P đã có hiệu lực nhưng cập nhật màn hình chưa xong, lần nhận lại không chạy phân bổ lần hai. Cần phản ánh kết quả hiện hữu hoặc tiến độ còn lại. Kết quả “đã nhận bản tin” không chứng minh mọi phần việc phía sau đã hoàn tất.

### 11.4. Hủy cạnh tranh với bàn giao

Cần một quyết định nhất quán cho cùng phần lượng: hủy có hiệu lực trước điểm bàn giao thì thu hồi quyền giao của lượng ấy; bàn giao đã thắng theo chính sách thì yêu cầu sau phải sang quy trình trả hàng phù hợp, không xóa lịch sử giao. Chỉ số tiền giống nhau không làm hai kết quả trở thành cùng một nghiệp vụ. P/Q và quyền hàng phải phản ánh đúng nhánh, không vừa giao A2 vừa báo hủy A2 thành công trước giao.

## 12. Hoàn theo nguồn và theo dõi công việc còn mở

### 12.1. Phân bổ tạo căn cứ, không tự chứng minh đã trả khách

Tại M5, Q1 = 130.000 và Q2 = 140.000. Việc phê duyệt kế hoạch hoàn, gửi R1/R2, nguồn tiếp nhận và hoàn thành công là những kết quả khác nhau. Nhân viên cần nhìn được từng nguồn thay vì một nhãn chung “hoàn 270.000”. Một nguồn thành công không làm nguồn kia tự xong.

Trong phạm vi mô hình không có biến động khác của bài, số được mở thêm cho nguồn g không vượt cả hai giới hạn:

```text
Phần nghĩa vụ chưa dành = Q_g - B_g
Hạn mức nguồn còn cho lần mới = C_g - F_g - B_g

Số hoàn mới ≤ min(Q_g - B_g, C_g - F_g - B_g)
```

Đây là giới hạn tiền theo sổ ca, **không** thay các ràng buộc thực tế của nguồn như khả năng hoàn từng phần, thời hạn, trạng thái giao dịch hoặc quy trình xác minh. Nếu giới hạn âm hoặc không giải thích được, phải dừng và đối chiếu, không tự ép về 0 để báo đạt. Nếu có tranh chấp/đảo thu, cần mô hình bổ sung trước khi dùng các công thức này.

### 12.2. Hoàn chưa rõ và hoàn thất bại

Khi R2 chưa rõ, B2 giữ 140.000 vì lần ấy vẫn có thể có hiệu lực. Q2 cũng vẫn 140.000 vì quyền khách chưa được giải quyết; không cộng B2 vào Q2 thành 280.000. Khi R2 hoàn thành, F2 tăng 140.000, Q2/B2 giảm tương ứng. Khi có kết luận thất bại cuối và không còn khả năng tác động, xử lý phần dành theo hồ sơ rồi mới đánh giá lần thay thế cho **cùng nghĩa vụ**; Q2 không tự mất chỉ vì một lần thực hiện lỗi.

Nếu khách cung cấp tài khoản khác hoặc đề nghị nhận tiền ngoài luồng, đó không tự là căn cứ đổi nguồn. Cần quy trình được phép, xác minh và thẩm quyền phù hợp. Không dùng sự thuận tiện của thao tác để phá liên kết người trả, nguồn và quyền đã được chấp nhận.

### 12.3. Màn hình và thông tin cho khách

Một trạng thái phù hợp có thể là: “Đã ghi nhận 930.000; hủy một hộp trà, cần hoàn 270.000. Đã hoàn 130.000, còn 140.000 đang xử lý. Phần hàng còn lại trị giá 660.000 tiếp tục theo điều kiện đã xác nhận.” Không nói khách còn nợ 140.000, cũng không báo đã hoàn toàn bộ khi R2 chưa có kết quả.

Màn hình hỗ trợ cần truy được đơn, phần lượng, nguồn, lý do hoàn, số còn mở và người phụ trách. Chỉ đưa dữ liệu nhận diện cần thiết; không yêu cầu hoặc hiển thị bí mật thẻ, mã xác thực hay thông tin của khách khác để chứng minh phân bổ.

## 13. Hồ sơ bàn giao và bộ tiêu chí nghiệm thu

### 13.1. Bộ thông tin tối thiểu

Bản bàn giao nên có bốn bảng liên kết, không chỉ một tổng đầu đơn:

- **Bảng nghĩa vụ:** phần k, dòng/phần lượng gốc, phiên giá, D ban đầu và D hiện hành, nguyên nhân thay đổi, nhóm giao liên quan.
- **Bảng khoản thu:** nguồn, định danh duy nhất, tiền tệ, C, bằng chứng có thẩm quyền, quan hệ lần thử và mốc được biết.
- **Bảng phân bổ:** nguồn g → phần k, số tiền P, chính sách/thứ tự, quyết định có hiệu lực, điều chỉnh và kết quả bị thay thế.
- **Bảng quyền trả lại:** nguồn, nguyên nhân, phần lượng liên quan, Q/F/B, các lần thực hiện, trạng thái chưa rõ và người xử lý.

Người kiểm thử phải có khả năng đi từ một hộp trà bị hủy tới giá thực trả 270.000, hai phần P nguồn, hai nghĩa vụ hoàn và kết quả nguồn. Cũng phải đi ngược từ C2 tới 390.000 đang đáp ứng bình/phí và 140.000 đã hoàn cho hộp trà hủy.

### 13.2. Mười tám tiêu chí có thể quan sát

| Mã | Cho trước – Khi | Kết quả bắt buộc |
|---|---|---|
| AC-01 | Đơn gốc có các K không chồng lặp; tạo hai nhóm giao | Tổng K bằng 930.000; tổng nhóm là cách gom cùng K, không thành 1.860.000 |
| AC-02 | C1 đã xác minh 400.000; áp thứ tự của ca | P-A1 = 270.000, P-A2 = 130.000; các phần khác 0; thiếu 530.000 |
| AC-03 | T2 chỉ mới giữ hạn mức 530.000 | Không ghi C2 hoặc P từ tiền chưa thu; không cho giao vượt chính sách |
| AC-04 | C2 thu thật 530.000 sau C1 | Chỉ điền thiếu: A2 140.000, B 360.000, S 30.000; tổng cột không vượt D |
| AC-05 | C2 qua callback, tra cứu và đối soát cùng danh tính | C2/P chỉ ghi một lần; không thêm lệnh giữ, giao hoặc xác nhận |
| AC-06 | Hai khoản thật cùng 530.000 cạnh tranh phần thiếu 530.000 | Ghi đủ hai khoản; chỉ một tổng 530.000 đáp ứng phần thiếu, phần kia được phân loại theo nguồn |
| AC-07 | Chấp nhận hủy đúng K-A2 theo giá đã chốt | D-A2/P-A2 về 0; Q1 = 130.000, Q2 = 140.000; còn D/P = 660.000 |
| AC-08 | Cùng yêu cầu hủy K-A2 tới lại | Không hủy K-A1, không nhả thêm trà, không tạo thêm Q hoặc lần hoàn độc lập |
| AC-09 | R1/R2 được gửi, chưa có kết quả cuối | F vẫn 0; Q = 270.000; B là phần dành trong Q, không tăng quyền lên 540.000 |
| AC-10 | R1 thành công 130.000, R2 chưa rõ | F1 = 130.000; Q1 = 0; Q2/B2 = 140.000; khách thấy tiến độ từng phần |
| AC-11 | R2 chưa rõ, khách hỏi lại hoặc tác vụ thử lại chạy | Tra cùng R2; không mở thêm 140.000 ngoài hạn mức chưa dành |
| AC-12 | R2 có kết luận thất bại không còn khả năng tác động | Quyền Q2 140.000 vẫn tồn tại; xử lý phần dành và lần thay thế theo đúng hồ sơ |
| AC-13 | Phần còn lại có P = D = 660.000 và quyền hàng hợp lệ | Được xét giao đúng 1 trà, 1 bình theo chính sách; không dùng Q2 như tiền mua thêm |
| AC-14 | Đã bàn giao phần hợp lệ, không điều chỉnh mới | D/P giữ giá trị 660.000; không tự tạo tiền thừa vì “đã giao xong” |
| AC-15 | Thu đã ghi nhưng phân bổ gián đoạn; sau đó A2 hủy | Tiếp tục phần việc thiếu trên hiện trạng, không cộng thu lại hoặc gán tiền vào phần đã hủy |
| AC-16 | Ca 303 đồng có A = 100 rồi B = 203 | Ma trận 34/33/33 và 67/68/68; mỗi cột 101, ổn định khi đổi thứ tự hiển thị |
| AC-17 | Toàn bộ đơn hủy hợp lệ, bình cuối đã thuộc khách khác; C2 tới muộn | Ghi tiền thật và quyền hoàn đủ theo nguồn; không phục hồi bình hoặc tạo đơn có hàng |
| AC-18 | Nguồn sai tiền tệ, liên kết chưa rõ hoặc dữ liệu cùng mã mâu thuẫn | Giữ bằng chứng và hồ sơ xác minh đúng phạm vi; chưa cho phân bổ/giao/hoàn theo suy đoán |

Ngoài các con số, cần quan sát số lượng giữ, nhả, giao, hủy và số lần thông báo có hiệu lực. “Tổng tiền không tăng” chưa đủ nếu kho nhận hai lệnh giao từ hai lần phát hiện cùng khoản thu.

## 14. Lỗi thường gặp và cách sửa

| Lỗi hoặc biểu hiện | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Chỉ có cờ đã trả ở đầu đơn | Không biết phần nào còn thiếu hoặc nguồn nào phải hoàn | Có phần nghĩa vụ và ma trận nguồn → phần với tổng đối chiếu |
| Một khoản thu bắt buộc thuộc riêng một dòng | Không biểu diễn được C1 400.000 đi qua hai phần | Cho quan hệ nhiều–nhiều có số tiền, không dùng một mã dòng thay toàn bộ phân bổ |
| Dòng hàng và nhóm giao cùng là nghĩa vụ cộng thêm | Nhân đôi số phải trả hoặc dùng lại một khoản thu | Chọn phần tiền gốc không chồng lặp, nhóm chỉ tham chiếu các phần ấy |
| Thấy cùng đơn thì bỏ khoản thu thứ hai | Che tiền thừa thật hoặc không ghi khoản bổ sung | Nhận diện khoản thu trong phạm vi nguồn trước khi phân loại |
| Đếm thông báo thành số khoản thu | Tạo C/P giả, dẫn tới hoàn hoặc giao không có căn cứ | Hợp nhất cùng sự thật qua nhiều kênh, giữ nhật ký tin riêng |
| Gán cả tiền đang chờ vào phần thiếu | Giao khi mới có yêu cầu hoặc giữ hạn mức | Chỉ dùng trạng thái có nghĩa thu theo hợp đồng phương thức |
| Khoản tới sau luôn chia theo tổng gốc | Một cột vượt D trong khi cột khác còn thiếu | Áp đúng phần còn thiếu và chính sách làm tròn hiện hành |
| Giữ P sau hủy rồi tạo thêm Q | Một đồng vừa phục vụ đơn vừa phải trả khách | Chuyển loại giá trị liên quan; kiểm đẳng thức theo từng nguồn |
| Cộng B thêm vào Q như quyền mới | Tưởng phải trả gấp đôi, chặn giao hoặc hoàn quá mức | B là phần dành trong Q, có quan hệ tới lần thực hiện |
| Lấy C − F làm toàn bộ tiền khả dụng | Dùng tiền phải trả hoặc chưa phân loại để bảo đảm giao | Tách P/Q/X và kiểm phần được phân bổ hợp lệ |
| Hoàn từ giao dịch mới nhất cho tiện | Vượt nguồn hoặc phá chính sách đã chốt | Theo liên kết P đã điều chỉnh và kế hoạch nguồn; thay đổi cần quyết định được phép |
| Hoàn lỗi là xóa quyền khách | Đóng hồ sơ trong khi khách chưa được trả | Giữ Q, phân biệt nghĩa vụ với lần thực hiện và kết quả |
| Sửa giỏ hiện tại để tính lại giá hoàn | Hủy 270.000 biến thành giá khác lời hứa | Dùng phiên giá, ưu đãi và phần lượng đã chấp nhận |
| Giao xong thì xóa D/P về 0 | Coi tiền của hàng đã giao là thừa hoặc tạo báo cáo sai | D là giá trị được giữ cho phần thực hiện, không phải việc giao còn chờ |
| Phân bổ đủ tiền tự giữ lại sản phẩm cuối | Hai khách cùng được hứa một đơn vị | Cửa quyền hàng riêng, phân xử thời điểm và không phục hồi ngầm |
| Hai tác vụ cùng kiểm rồi cùng gán đủ | Tổng cột vượt D dù mỗi tác vụ tự thấy hợp lệ | Yêu cầu một kết quả chốt nhất quán, kiểm đồng thời và khôi phục sau gián đoạn |

Không nên vá những lỗi này bằng cách chỉnh nhãn cuối cho “đẹp”. Hồ sơ phải giải thích được các chuyển dịch tiền, lượng và quyền trong cả quá trình; nếu một số không có nguồn hoặc lý do, chưa đủ cơ sở đóng hồ sơ.

## 15. Bài thực hành

Các bài sau độc lập với MOC-2605 và độc lập với nhau. Không cộng khoản thu/hoàn của bài này sang bài khác. Người học nên tự lập bảng trước khi mở đáp án. Không cần chọn công nghệ lưu trữ; đầu ra cần là chính sách, liên kết và kết quả quan sát được.

### Bài 1. Một phần hàng nhận tiền từ hai nguồn

Đơn có K1 = 220.000, K2 = 330.000, K3 = 50.000 phí; tổng 600.000. Nguồn A thu thật 250.000 rồi nguồn B thu thật 350.000. Chính sách điền theo K1, K2, K3; mỗi khoản chỉ điền phần còn thiếu. Sau khi đủ tiền, trước kho, khách được chấp nhận hủy toàn K2. K1 vẫn giao, phí 50.000 không hoàn. Hoàn bám phân bổ gốc; chưa có hoàn hoặc nguồn khác.

Nộp: ma trận trước hủy, ma trận sau hủy, Q theo từng nguồn, D/P còn lại; trạng thái khi hoàn A đã xong nhưng hoàn B còn chưa rõ. Nêu hai tác động không được lặp khi thông báo B và yêu cầu hủy tới lại.

<details>
<summary>Tự đối chiếu Bài 1</summary>

A điền K1 220.000 và K2 30.000. B điền K2 300.000 và K3 50.000. Tổng nguồn 250.000/350.000, tổng phần 220.000/330.000/50.000.

Sau hủy: D2/P2 = 0, D/P còn 270.000; A giữ P1 = 220.000 và Q-A = 30.000; B giữ P3 = 50.000 và Q-B = 300.000. Không hoàn toàn bộ 330.000 từ B vì phần K2 đã nhận 30.000 của A theo chính sách bám nguồn.

Khi hoàn A thành công: F-A = 30.000, Q-A = 0; nếu hoàn B đã gửi nhưng chưa rõ thì Q-B = B-B = 300.000, F-B = 0. Tổng tiền ròng thực tế 570.000, trong đó chỉ 270.000 đang được giữ cho phần đơn, 300.000 vẫn phải trả lại. Phí vẫn 50.000 theo đề, không nhân phí do có hai nguồn.

Tin B tới lại không tăng C hoặc P; cùng hủy K2 không hủy K1 hoặc thêm Q. Giữ lịch sử hủy, hoàn và lượng chưa giao; chỉ xét giao K1 khi quyền hàng và chính sách bàn giao đều hợp lệ.

</details>

### Bài 2. Hai khoản thật cùng điền một phần thiếu

Đơn độc lập gồm K-X = 300.000, K-Y = 200.000, không phí. Một khoản W 100.000 đã thu và phân bổ vào K-X. Phần thiếu còn 400.000. Hai khoản thật C-A và C-B, mỗi khoản 400.000, cùng được xác minh. Chính sách có một quyết định phân bổ hiệu lực chọn A điền thiếu trước: 200.000 vào K-X, 200.000 vào K-Y. Toàn bộ B phải trả lại vì thừa, không thay nguồn sau mỗi thông báo.

Trước khi hoàn B có kết quả cuối, hủy K-Y được chấp nhận; hoàn phần Y bám nguồn A. R-B 400.000 đã được nguồn tiếp nhận nhưng chưa rõ. Chưa có hoàn thành công, không điều chỉnh khác.

Nộp bảng C/P/Q/B theo từng nguồn; số còn thiếu; tối đa được mở thêm cho nghĩa vụ hủy từ A và cho nghĩa vụ thừa từ B theo sổ ca. Viết bốn tiêu chí về hai khoản thật, phân bổ cạnh tranh, hoàn đang chờ và hủy một phần.

<details>
<summary>Tự đối chiếu Bài 2</summary>

Tổng C = 100.000 + 400.000 + 400.000 = 900.000. Sau hủy Y, D-X = 300.000, D-Y = 0. W vẫn có P-X = 100.000. A còn P-X = 200.000 và Q-A = 200.000. B không có P; Q-B = 400.000, B-B = 400.000. F của cả ba bằng 0, X bằng 0. Tổng kiểm: 900.000 = 300.000 P + 600.000 Q. Không cộng B-B thêm vào 600.000.

Các phần còn thực hiện đã đủ tiền nên U toàn đơn bằng 0. Theo sổ và giả định phương thức cho phép của bài, A chưa có hoàn dành nên có thể mở tối đa 200.000 cho quyền hủy; B không được mở thêm cho cùng quyền thừa vì toàn bộ 400.000 đã dành cho R-B còn khả năng thực hiện. Tra R-B, không phát R-B-new chỉ vì chờ lâu. Tổng cần trả là 600.000 nhưng không hoàn cả 600.000 từ A chỉ có 400.000 và vẫn đang đáp ứng X 200.000.

Bốn tiêu chí mẫu: (1) C-A/C-B khác danh tính đều được ghi, tổng C không giảm còn 500.000; (2) chỉ A điền phần thiếu theo quyết định hiệu lực, không làm K-X/K-Y vượt 300.000/200.000 trước hủy; (3) R-B chưa rõ giữ Q/B 400.000 và gửi lại không sinh hoàn độc lập; (4) hủy Y chỉ chuyển 200.000 P của A sang Q, không nhân quyền hoàn thừa B hoặc tạo thiếu tiền cho X.

</details>

### Bài 3. Một đồng dư phải theo phần đã chốt

Đơn có K10 = 101, K20 = 101, K30 = 101 đồng, không phí. A thu thật 100, chia theo tỷ trọng ba phần ban đầu, phần nguyên trước, đồng dư theo phần lẻ và mã phần tăng dần. B thu thật 203, chia theo phần còn thiếu hiện hành. Sau khi đủ, K10 được hủy hợp lệ, hai phần kia vẫn thực hiện. Chính sách hoàn bám nguồn; chưa có khoản hoàn.

Nộp ma trận A/B, Q theo nguồn sau hủy, D/P còn lại. Một nhân viên đề nghị làm tròn lại A thành 33 cho mỗi phần khi hoàn rồi dồn đồng còn lại vào K30; giải thích vì sao không được làm vậy. Viết hai kiểm tra cho việc đổi thứ tự hiển thị và gửi lại hủy.

<details>
<summary>Tự đối chiếu Bài 3</summary>

A phân bổ 34/33/33, tổng 100; B phân bổ 67/68/68, tổng 203. Mỗi phần nhận đúng 101. Hủy K10 tạo Q-A = 34 và Q-B = 67, tổng 101. D/P còn lại 202 gồm K20/K30, mỗi phần 101; P còn của A là 66, của B là 136. Kiểm nguồn: A 100 = 66 + 34, B 203 = 136 + 67.

Làm tròn lại khi hoàn thay đổi ảnh chụp quyền nguồn của K10 và chuyển một đồng sang phần khách giữ mà không có quyết định phân bổ lại được phép. Giá trị nhỏ không khiến thay đổi đó trở thành đúng. Nếu quy trình chọn quy tắc lũy kế thay vì cấp đơn vị cố định, phải chốt và chứng minh tương đương trước, không đổi sau khi biết phần nào được hủy.

Đổi thứ tự màn hình không đổi ma trận nguồn hoặc đồng dư. Cùng yêu cầu hủy K10 tới lại không hủy K20, không tăng Q từ 101 thành 202 và không mở hai lần hoàn độc lập cùng quyền. Sau hoàn đủ, F tổng 101, P/D tổng 202; không thiếu hay thừa một đồng.

</details>

### Bài 4. Đủ tiền nhưng phần hàng đã mất quyền thực hiện

Đơn độc lập K-A = 400.000, K-B = 200.000 và K-S = 20.000 phí, tổng 620.000. C1 đã thu 300.000 và phân bổ vào K-A. C2 dự kiến thu 320.000 còn chưa rõ. Tới hạn, quyết định hủy toàn bộ hợp lệ đã chốt, toàn bộ giữ chỗ được giải phóng; sản phẩm cuối của K-B được cấp cho khách khác. Chính sách hoàn đủ cả phí khi không thực hiện đơn. Chưa có hoàn hoặc điều chỉnh khác.

Sau đó nguồn xác minh C2 đã thu 320.000. Mốc nguồn có thể sớm hơn hạn, nhưng chính sách của ca yêu cầu quyết định chấp nhận có đủ bằng chứng và quyền hàng trước hạn, không bảo đảm hồi tố. Nhân viên muốn điền C2 vào K-A 100.000, K-B 200.000 và phí 20.000 để đưa đơn về “đủ tiền, chờ giao”.

Nộp quyết định tiền/hàng đúng; bảng C/P/Q từng nguồn; điều kiện xử lý nếu khách muốn mua lại. Viết bốn tiêu chí về tiền muộn, nguồn hoàn, sản phẩm cuối và cùng thông báo C2 tới lại. Không giả định có hàng thay thế.

<details>
<summary>Tự đối chiếu Bài 4</summary>

Đơn vẫn hủy. D của cả ba phần bằng 0; P của C1 phải được chuyển khỏi nghĩa vụ đã dừng, C2 mới tới không có phần hợp lệ để điền. C1 = 300.000, P1 = 0, Q1 = 300.000; C2 = 320.000, P2 = 0, Q2 = 320.000. F/B/X đều bằng 0 trước khi mở hoàn. Tổng C/Q = 620.000; không có khoản thiếu mà khách phải trả.

Không phục hồi đơn và không lấy K-B của khách khác. Mốc nguồn sớm giải thích sự thật tiền, không sửa ngầm cửa chấp nhận đã công bố. Nếu có nghi vấn quyết định hủy thực tế không hợp lệ, cần điều tra bằng chứng ấy, không tự chọn một chính sách khác cho thuận kết quả.

Khách muốn mua lại cần một quyết định được phép với nguồn hàng thực có, giá/điều kiện hiện tại và quan hệ tiền rõ. Không dùng lại tiền đang dành cho một lần hoàn còn có thể thành công; không hứa sản phẩm chưa có chỉ vì đã có 620.000.

Bốn tiêu chí: (1) C2 thật được ghi dù đơn hủy, không bỏ tiền khách; (2) quyền hoàn là 300.000 từ C1 và 320.000 từ C2 theo nguồn, chưa gửi không báo đã hoàn; (3) nhận tiền muộn không cấp lại sản phẩm cuối hoặc thêm giữ chỗ; (4) cùng C2 được báo lại không tăng C/Q hoặc tạo thêm lần hoàn độc lập. Hủy toàn bộ và tiền đã thu cùng tồn tại mà không mâu thuẫn vì chúng thuộc hai trục khác nhau.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao tổng đã thu bằng tổng đơn vẫn chưa chứng minh ma trận phân bổ đúng?
2. Khi một hộp trà nhận 130.000 từ C1 và 140.000 từ C2, hai lần hoàn có tạo hai quyền hoàn 270.000 không?
3. Vì sao B không được cộng thêm vào Q, và vì sao gửi yêu cầu hoàn chưa làm Q giảm?
4. Sau khi một nhóm giao hoàn tất, D/P của nhóm ấy có tự về 0 không? Điều gì mới được thay đổi chúng?
5. Cùng khoản thu đã ghi nhưng phân bổ chưa xong khác gì hai khoản thu thật cùng đáp ứng phần thiếu?
6. Vì sao quyết định phân bổ lại cần kiểm tra lần hoàn chưa rõ và quyền hàng hiện hành, dù tổng tiền mới vẫn khớp?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Tổng có thể che việc một nguồn bị dùng hai lần hoặc một phần thừa trong khi phần khác thiếu cùng số tiền. Phải đối chiếu cả hàng nguồn, cột nghĩa vụ, chính sách và phiên hiệu lực; đúng tổng chỉ là một kiểm tra trong nhiều kiểm tra.
2. Không. Đó là hai thành phần thực hiện cùng quyền 270.000 của một phần lượng, lần lượt 130.000 và 140.000. Chỉ phần thành công mới được tính đã giải quyết; không mở hai quyền mỗi quyền 270.000 hoặc dùng một kết quả để đóng phần nguồn khác còn chờ.
3. B là giá trị đã dành cho lần hoàn còn khả năng tác động, nằm trong nghĩa vụ Q chưa giải quyết. Cộng thêm sẽ đếm cùng tiền hai lần; xóa Q khi mới gửi lại giải phóng giả tiền vẫn thuộc khách. Khi hoàn thành công, chuyển cùng giá trị từ Q sang F và giảm B tương ứng.
4. Không. D là giá trị được giữ cho phần đã hoặc còn thực hiện; P giải thích nguồn đang đáp ứng giá trị ấy. Bàn giao không xóa thỏa thuận giá. Quyết định hủy/trả hoặc điều chỉnh được phép mới thay đổi D/P theo phạm vi, đồng thời giữ lịch sử đã giao.
5. Với cùng khoản, chỉ bổ sung bằng chứng và tiếp tục phần việc thiếu trên hiện trạng; C không tăng. Với hai khoản thật, phải ghi đủ C của cả hai nhưng chỉ một tổng phần thiếu được đáp ứng; phần vượt được phân loại và xử lý theo nguồn, không bỏ khoản thứ hai như tin trùng.
6. Một phần tiền có thể đang dành cho lần hoàn vẫn có thể thành công, hoặc đang bảo đảm cam kết hàng. Chuyển nó chỉ để khớp tổng có thể vừa hoàn vừa dùng lại cùng tiền hoặc làm phần đã cam kết thiếu nguồn. Cần căn cứ, thẩm quyền, phiên và dấu vết điều chỉnh, không tự đổi nguồn cho thuận tiện.

</details>

## 17. Checklist nghiệm thu

- [ ] Xác định phần nghĩa vụ gốc không chồng lặp; nhóm giao chỉ gom cùng phần chứ không cộng nghĩa vụ lần nữa.
- [ ] Truy được giá từng phần lượng từ phiên đơn, ưu đãi và chính sách phí đã chấp nhận, không từ giỏ hiện tại.
- [ ] Phân biệt lần thử, quyền thu và khoản thu thật; chỉ bằng chứng phù hợp mới tăng C hoặc phần được đáp ứng.
- [ ] Chốt thứ tự/phạm vi phân bổ và quy tắc phần dư; tổng mỗi cột không vượt D hiện hành.
- [ ] Kiểm từng hàng C = F + tổng P + Q + X; B nằm trong Q và không bị cộng thêm như tiền độc lập.
- [ ] Thử một khoản đáp ứng nhiều phần và một phần nhận nhiều khoản; truy ngược nguồn hoàn đúng phần bị hủy.
- [ ] Thử tin khác mã về cùng khoản và hai khoản thật; trường hợp đầu không tăng tiền, trường hợp sau ghi đủ tiền và phân loại phần vượt.
- [ ] Thử hai tác vụ cùng điền phần thiếu và khôi phục sau gián đoạn; chỉ một kết quả phân bổ có hiệu lực trên hiện trạng.
- [ ] Hủy một phần chuyển đúng P sang Q theo từng nguồn, không xóa lịch sử C, không hủy hoặc nhả lượng thứ hai khi gửi lại.
- [ ] Tra lần hoàn còn xử lý trước khi mở thêm; số mới không vượt phần Q chưa dành, hạn mức nguồn và điều kiện phương thức.
- [ ] Bàn giao chỉ xét phần tiền và lượng hiện hành; tiền đến sau hủy không phục hồi sản phẩm cuối đã thuộc khách khác.
- [ ] Thông tin khách tách đã thu, đã hoàn và phần còn chờ theo nguồn; công việc chưa giải quyết có người phụ trách, không lộ bí mật thanh toán.

## 18. Chốt bản phân tích bằng các câu trả lời có thể truy ngược

Một bản phân tích tốt không chỉ giải thích được “đơn đã trả 930.000”. Nó phải chỉ ra 400.000 và 530.000 là hai khoản thu nào; 270.000 của hộp trà bị hủy được đáp ứng từ 130.000 và 140.000 ra sao; tại sao sau hủy vẫn giữ hợp lệ 660.000; và tại sao một lần hoàn chưa rõ không cho phép chi lại cùng số tiền.

Trước khi bàn giao, cần thống nhất được đơn vị phần nghĩa vụ, chính sách phân bổ, dữ liệu nhận diện nguồn, điểm quyết định có hiệu lực và cách xử lý phần chưa biết. Cần đối chiếu được theo cả hàng nguồn lẫn cột nghĩa vụ, đồng thời giữ quyền hàng độc lập với trạng thái tiền. Chỉ khi ấy các đội bán hàng, kho, thanh toán và hậu mãi mới đang nói về cùng một quyền lợi thay vì bốn tổng tiền có vẻ giống nhau.

## 19. Tài liệu tham khảo

Các nguồn dưới đây giúp đối chiếu đối tượng và giới hạn của hệ thống thực tế. Chúng không mặc định áp đặt chính sách điền theo thứ tự K của ca Mộc; chính sách phân bổ xuống phần nghĩa vụ vẫn cần được chốt riêng.

1. [commercetools APIs — Payments](https://docs.commercetools.com/api/projects/payments): Tra quan hệ giữa hồ sơ thanh toán, giao dịch giữ/thu/hoàn và trạng thái; dùng để tách khoản dự kiến khỏi sự thật tiền đã xảy ra.
2. [Shopify GraphQL Admin — OrderTransaction](https://shopify.dev/docs/api/admin-graphql/latest/objects/OrderTransaction): Tra loại, trạng thái, số tiền/tiền tệ và quan hệ giao dịch cha; dùng để đặt yêu cầu truy nguồn thu–hoàn thay vì chỉ giữ một nhãn trên đơn.
3. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn từng phần, nhiều lần hoàn theo khoản gốc và giới hạn tổng, cùng tình trạng hoàn chưa thành công; dùng kiểm kế hoạch nguồn và tiến độ của từng nghĩa vụ trả lại.
