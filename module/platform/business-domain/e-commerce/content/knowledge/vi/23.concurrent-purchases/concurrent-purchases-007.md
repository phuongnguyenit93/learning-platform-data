# Kiểm soát giới hạn mua khi khách đặt đồng thời trên nhiều phiên

> **Trọng tâm bài học:** Xác định một phạm vi hạn mức xuyên phiên và đặc tả cách dành, sử dụng hoặc cấp lại quyền mua theo từng phần số lượng. **Nguyên tắc cốt lõi:** Chống gửi lại bảo vệ một thao tác, còn phân xử trên phạm vi chung mới bảo vệ tổng giữa nhiều ý định độc lập; tiền hoàn và hàng nhập lại không tự tạo quyền mua mới.

## Mục tiêu học tập

- Phân biệt giới hạn mỗi dòng, mỗi đơn, mỗi phiên và mỗi chủ thể trong một kỳ bằng phạm vi cộng dồn cụ thể.
- Thiết kế danh tính phạm vi, kỳ và đơn vị quy đổi để các thiết bị cùng dùng đúng lượng đã sử dụng và đang giữ.
- Tính L, C, H và A qua cạnh tranh cấp quyền, chuyển vào đơn, hủy từng phần và trả sau giao mà không đếm chồng.
- Đặc tả kết quả phát lại, xung đột dữ kiện, kết quả chưa rõ và cạnh tranh hết hạn–chấp nhận bằng chứng từ có thẩm quyền.
- Viết tiêu chí nghiệm thu đối chiếu riêng hạn mức, tồn, ưu đãi và tiền, đồng thời bảo vệ quyền xem lịch sử của khách.

## 1. Một khách có thể tạo nhiều yêu cầu hợp lệ nhưng không có nhiều hạn mức

Chương trình quy định mỗi khách được mua tối đa ba sản phẩm. Khách mở hai tab, mỗi tab đặt hai chiếc. Cả hai tab đều đọc “đã mua 0, còn được mua 3”, đều có đủ hàng và đều thanh toán thành công. Nếu cửa hàng chỉ kiểm tra tổng đã mua trước khi tạo đơn, hai đơn có thể cùng được nhận với tổng bốn chiếc.

Đây không nhất thiết là hai yêu cầu trùng. Khách có thể chủ động tạo hai lần mua với hai mã xác nhận khác nhau. Chống tạo trùng bảo vệ một lần mua khỏi bị thực hiện nhiều lần; kiểm soát giới hạn bảo vệ **tổng quyền mua của một chủ thể trên nhiều lần mua**, kể cả khi từng lần đều có danh tính riêng và nội dung hợp lệ.

Vì vậy, câu hỏi phân tích không phải “đã khóa nút mua ở tab này chưa?” mà là:

> Các yêu cầu nào cùng sử dụng một hạn mức, tại thời điểm nào quyền mua được dành hoặc được sử dụng, và bằng chứng nào ngăn hai phiên cùng chiếm phần cuối?

Một đặc tả đạt yêu cầu phải giải thích đồng thời bốn sổ khác nhau: hạn mức mua của khách, hàng khả dụng, quyền hưởng ưu đãi và tiền. Còn hạn mức không có nghĩa còn hàng. Có tiền đã thu không có nghĩa được vượt giới hạn. Hoàn tiền cũng không mặc nhiên trả lại quyền mua.

Các con số và chính sách trong bài là dữ kiện giả định để thực hành phân tích nghiệp vụ. Cửa hàng thực tế phải chốt phạm vi giới hạn, cách nhận diện khách và quy tắc hoàn trả hạn mức trước khi áp dụng.

## 2. Chốt hợp đồng giới hạn trước khi đếm

### 2.1. “Tối đa ba” còn thiếu những gì?

Một nhãn “tối đa ba sản phẩm/khách” chưa đủ để thiết kế hành vi. Ít nhất phải xác định những chiều sau:

| Chiều chính sách | Câu hỏi phải trả lời | Ví dụ chốt được |
| --- | --- | --- |
| Chủ thể | Theo tài khoản, người đã xác minh, doanh nghiệp hay một đối tượng khác? | Theo tài khoản khách đã đăng nhập của cửa hàng |
| Phạm vi hàng | Theo SKU, sản phẩm có nhiều biến thể, nhóm hàng hay toàn chương trình? | Cộng cả màu xanh và trắng của sản phẩm P-BINH |
| Đơn vị tính | Chiếc, hộp, bộ hay số lượng quy đổi? | Một hộp ba chiếc sử dụng ba đơn vị hạn mức |
| Kỳ áp dụng | Theo ngày địa phương, khoảng trượt hay toàn đợt? | Toàn đợt CT-12 từ lúc bắt đầu đến lúc kết thúc công bố |
| Sự kiện sử dụng | Khi nhận đơn, thu tiền, xuất hay giao thành công? | Khi cửa hàng chấp nhận đơn; trước đó có quyền giữ hạn mức tạm |
| Quyền đang chờ | Có trừ phần đang giữ ở phiên khác không? | Có, quyền giữ còn hiệu lực ở mọi thiết bị đều chiếm hạn mức |
| Hủy và trả | Trường hợp nào được cấp lại? | Hủy trước bàn giao được cấp lại; trả sau giao không cấp lại trong đợt |
| Ngoại lệ | Ai được duyệt, đến mức nào và lưu căn cứ gì? | Không cho nhân viên bán hàng tự vượt mức bằng ghi chú |

Không để nhóm giao diện, chăm sóc khách hàng và xử lý đơn tự suy những chiều này theo cách khác nhau. Quy tắc hoàn tiền có thể ở chính sách khác nhưng quan hệ với hạn mức phải được ghi rõ.

### 2.2. Phân biệt các giới hạn gần giống nhau

| Loại giới hạn | Đối tượng bị chặn | Vì sao không thay thế giới hạn mua của khách? |
| --- | --- | --- |
| Số lượng tối đa mỗi dòng | Một dòng trong một đơn | Khách có thể tạo dòng khác hoặc đơn khác |
| Số lượng tối đa mỗi đơn | Một đơn | Hai đơn hợp lệ vẫn cộng thành vượt mức |
| Số lượng mỗi phiên | Một phiên trình duyệt | Thiết bị khác có phiên khác nhưng cùng khách |
| Số lượng mỗi khách trong chương trình | Tất cả lần mua thuộc cùng chủ thể và đợt | Đây mới là phạm vi cần bảo vệ xuyên phiên trong ví dụ |
| Tổng tồn dành cho bán | Nguồn hàng | Có đủ hàng cho mọi người không chứng minh một khách còn quyền mua |
| Số lượt mã của khách | Quyền dùng một ưu đãi | Một lượt mã có thể dùng cho hai sản phẩm; đếm lượt không bằng đếm chiếc |
| Tổng suất chương trình | Toàn bộ khách tham gia | Bảo vệ tổng ngân sách hoặc tổng suất, không phân chia quyền từng khách |

Nếu cùng lúc có “tối đa hai chiếc/đơn” và “tối đa ba chiếc/khách/đợt”, yêu cầu mới phải đạt cả hai. Không cộng hai trần thành năm và cũng không chỉ kiểm tra trần nhỏ hơn mà bỏ phạm vi còn lại.

### 2.3. Phạm vi cộng dồn phải có danh tính ổn định

Có thể mô tả một phạm vi kiểm soát bằng bộ:

```text
chủ cửa hàng + chủ thể mua + chính sách giới hạn + kỳ áp dụng + nhóm hàng tính chung
```

Mã phiên, mã giỏ, mã thiết bị và mã yêu cầu chỉ giúp truy vết các hành động. Chúng không được làm phạm vi cộng dồn tách ra nếu chính sách công bố là theo khách.

Ngược lại, hai cửa hàng độc lập không tự chia sẻ lịch sử mua chỉ vì khách dùng chung email, trừ khi đó là phạm vi đã được thiết kế và cho phép. Mô hình nhiều người bán phải nêu giới hạn thuộc sàn, người bán hay cả hai.

## 3. Nhận diện khách xuyên phiên mà không tạo cảm giác chắc chắn giả

### 3.1. Tài khoản là chủ thể hay chỉ là một dấu hiệu?

Nếu chính sách áp dụng theo tài khoản đã đăng nhập, hai tab trên máy tính và điện thoại cùng tài khoản phải nhìn cùng một tập quyền. Đăng xuất, xóa giỏ hoặc tạo phiên mới không làm mất lượng đã dùng.

Nếu cửa hàng muốn giới hạn theo một người thực nhưng chỉ có tài khoản tự đăng ký, phải ghi nhận giới hạn của bằng chứng: một người có thể có nhiều tài khoản. Không mô tả giải pháp theo tài khoản như bảo đảm tuyệt đối mỗi người chỉ mua được ba chiếc.

Với mua không đăng nhập, cần chọn rõ một trong các cách nghiệp vụ phù hợp:

- Yêu cầu đăng nhập hoặc xác minh trước khi dành quyền của chương trình giới hạn.
- Chấp nhận giới hạn theo định danh khách vãng lai đã công bố, đồng thời thừa nhận mức bảo đảm thấp hơn.
- Chuyển các trường hợp chưa nhận diện đủ sang luồng kiểm tra trước khi chấp nhận, không tự coi là còn toàn bộ hạn mức.

Việc chọn cách nào phụ thuộc mục tiêu công bằng, trải nghiệm mua, dữ liệu được phép dùng và khả năng hỗ trợ. Không tự thu thêm giấy tờ nhạy cảm chỉ để làm một phép đếm thuận tiện hơn.

### 3.2. Không suy người mua chỉ từ dữ liệu dùng chung

Địa chỉ giao, số điện thoại liên hệ, mạng truy cập hoặc thiết bị có thể được nhiều người dùng chung. Một gia đình có thể có hai người mua độc lập; một văn phòng có nhiều tài khoản cùng nhận hàng. Ngược lại, một khách có thể dùng nhiều địa chỉ hoặc đổi điện thoại.

Những dấu hiệu này có thể phục vụ một luồng kiểm tra theo chính sách, nhưng không mặc nhiên là khóa hạn mức. Cần nêu ai xác minh, khách nhận thông báo gì và cách khiếu nại khi bị gộp nhầm. Không gửi thông tin mua của tài khoản khác để giải thích một quyết định từ chối.

### 3.3. Đăng nhập giữa chừng và hợp nhất tài khoản

Tình huống nguy hiểm là giỏ vãng lai đã giữ hai đơn vị, sau đó khách đăng nhập vào tài khoản đang có hai đơn vị sử dụng trong trần ba. Nếu giữ giỏ cũ và tạo thêm quyền mới theo tài khoản, hệ thống vừa vượt giới hạn vừa đếm quyền hai lần.

Đặc tả phải yêu cầu:

1. Chốt chủ thể có hiệu lực trước khi công nhận lần xác nhận mua.
2. Tra lượng đã dùng và các quyền đang giữ của chủ thể đích.
3. Chuyển hoặc thay thế đúng quyền cũ bằng một quyết định có truy vết, không sao chép quyền.
4. Nếu tổng không hợp lệ, không báo chấp nhận toàn bộ; đưa ra phương án được phép hoặc giải phóng quyền tạm theo kết quả đã chốt.
5. Không để tiến trình dọn phiên cũ giải phóng nhầm quyền đã chuyển sang tài khoản.

Hợp nhất hai tài khoản cũng cần kiểm tra tổng lịch sử và quyền còn hiệu lực. Đổi mã chủ thể không được tạo lại hạn mức ban đầu. Nếu quá trình hợp nhất đang chưa rõ kết quả, không cho cả hai danh tính cùng nhận thêm phần cuối.

## 4. Đếm lượng đã sử dụng và lượng đang giữ theo cùng một ý nghĩa

### 4.1. Mô hình tham chiếu của bài

Trong mô hình chính, giới hạn theo lượng đơn đã được cửa hàng chấp nhận, có giữ tạm trước khi chấp nhận. Tại một phạm vi và một mốc nhất quán:

```text
L = trần số lượng theo chính sách
C = lượng hạn mức đã sử dụng còn được tính trong kỳ
H = lượng giữ hạn mức tạm còn hiệu lực, chưa chuyển vào C
A = max(0, L - C - H)
```

Với yêu cầu dành mới `q`, điều kiện lượng là `q > 0` và `C + H + q <= L`. Điều kiện này còn phải đi cùng xác minh chủ thể, phạm vi, kỳ và danh tính lần mua.

Đừng hiểu `C` là số đã giao hoặc tiền thu chia đơn giá. Nó là lượng đã sử dụng theo chính sách của chương trình. Hai chiếc có giá khác nhau vẫn có thể cùng sử dụng hai đơn vị hạn mức.

### 4.2. Chuyển giữ sang sử dụng không được trừ hai lần

| Tác động | Thay đổi H | Thay đổi C | Ý nghĩa |
| --- | --- | --- | --- |
| Cấp giữ mới q | Tăng q | Không đổi | Phần quyền tạm không còn cho phiên khác sử dụng |
| Chấp nhận đúng phần q đã giữ | Giảm q | Tăng q | Chuyển loại quyền, tổng chiếm chỗ không tăng |
| Bỏ checkout hoặc hết hạn đã xác minh | Giảm phần còn giữ | Không đổi | Trả phần tạm chưa dùng |
| Hủy trước bàn giao đủ điều kiện cấp lại | Không đổi | Giảm phần được duyệt | Trả hạn mức theo chính sách, không theo số thông báo |
| Giao hàng | Không đổi | Không đổi | Đã sử dụng từ lúc nhận đơn nên không tính thêm |
| Trả sau giao trong chính sách không cấp lại | Không đổi | Không đổi | Có thể hoàn tiền nhưng không mở lại quyền mua |

Nếu nghiệp vụ chọn sự kiện sử dụng khác, phải thay cả mô hình. Ví dụ chỉ tính giao thành công vẫn cần một lớp quyền đang mở cho các đơn chưa giao; nếu không, khách có thể tạo nhiều đơn trước khi giao chiếc đầu tiên. Không ghép định nghĩa C của mô hình này với công thức H của mô hình khác.

### 4.3. Hủy một phần và phần số lượng

Một dòng ba chiếc có thể giao hai, hủy một. Nếu hủy đủ điều kiện cấp lại, chỉ một chiếc giảm C. Không đưa cả dòng về chưa mua và không cấp lại hai chiếc đã giao.

Nếu dòng được chia sang hai kho hoặc hai kiện, các phân bổ con chỉ giải thích cách thực hiện cùng một nghĩa vụ. Không cộng hạn mức của dòng cha với số lượng từng kiện. Ngược lại, nếu hai đơn độc lập đều đã chấp nhận, phải cộng cả hai dù chúng có cùng mã sản phẩm và cùng ngày.

### 4.4. Biến thể, bộ và đơn vị quy đổi

Chính sách có thể cộng mọi màu của cùng sản phẩm, nhưng kiểm soát tồn theo từng SKU. Hai màu phải dùng chung phạm vi hạn mức nếu đã công bố như vậy, trong khi nguồn hàng của chúng vẫn riêng.

Với hộp hoặc bộ, lưu số lượng thương mại và lượng quy đổi dùng hạn mức. Một hộp ba chiếc không thể vừa bị tính một ở checkout vừa bị tính ba khi giao. Bảng quy đổi phải theo phiên chính sách được chốt; đổi quy cách danh mục hôm sau không được làm lịch sử mua tự biến nghĩa.

## 5. Điểm phân xử giữa các phiên và kết quả phải quan sát được

### 5.1. Kiểm tra trên màn hình chỉ là tham khảo

Hai phiên có thể cùng đọc A = 3. Đọc mới hơn không tự ngăn cạnh tranh; cả hai bản đọc vẫn có thể xảy ra trước bất kỳ quyết định dành quyền nào.

Đặc tả cần một điểm quyết định có thẩm quyền để **kiểm tra và ghi nhận việc dành quyền như một kết quả không thể tách rời đối với cùng phạm vi**. Đây là yêu cầu nghiệp vụ, không bắt buộc một công nghệ lưu trữ cụ thể.

Với trần ba, C = 0, H = 0 và hai ý định mỗi ý định hai chiếc:

| Kết quả phân xử | H sau quyết định | Hành vi hợp lệ |
| --- | --- | --- |
| Ý định A được cấp hai | 2 | Có bằng chứng giữ hạn mức cho A |
| Ý định B xin hai sau điểm chốt của A | Vẫn 2 | Từ chối hoặc đề xuất một theo chính sách, không âm thầm nhận hai |
| A gửi lại cùng danh tính và dữ kiện | Vẫn 2 | Trả lại kết quả của A, không cấp thêm hai |
| B xác nhận phương án một bằng ý định phù hợp | 3 | Chỉ cấp một sau khi kiểm tra lại các điều kiện hiện tại |

Không yêu cầu A phải là người thắng trong mọi lần kiểm thử nếu chính sách không có ưu tiên. Yêu cầu cứng là chỉ các kết quả phù hợp bất biến được công nhận; cả A và B cùng thắng hai là sai.

Sơ đồ sau làm rõ hai cửa độc lập: nhận diện thao tác đã có trước, rồi mới xét cấp quyền cho một ý định mới. Một phiên mới không được tự tạo phạm vi mới.

```mermaid
flowchart TD
    A["Nhận bản xác nhận mua từ một phiên"] --> B["Xác minh chủ thể, nhóm hàng, kỳ và chính sách"]
    B --> C{"Đã có cùng danh tính thao tác?"}
    C -- "Có" --> D{"Dữ kiện có tương đương?"}
    D -- "Không" --> E["Trả xung đột, không sửa quyền gốc"]
    D -- "Có" --> F["Đọc kết quả gốc hoặc đối chiếu nếu chưa rõ"]
    C -- "Chưa có" --> G["Đọc C và H trong cùng phạm vi"]
    G --> H{"Kiểm tra và cấp q có giữ C cộng H cộng q không vượt L?"}
    H -- "Không" --> I["Từ chối hoặc chào phương án cần xác nhận mới"]
    H -- "Có" --> J["Ghi một quyền tạm và tăng H đúng q"]
    J --> K{"Đủ các điều kiện nhận đơn khác?"}
    K -- "Có" --> L["Chuyển H sang C và liên kết đơn đã nhận"]
    K -- "Chưa rõ" --> M["Giữ hồ sơ đối chiếu, không cấp bù bằng mã mới"]
    K -- "Dừng đã xác minh" --> N["Giải phóng đúng quyền tạm chưa chuyển"]
    M --> K
```

Sơ đồ mô tả kết quả nghiệp vụ cần bảo vệ, không chỉ định thuật toán hay yêu cầu mọi sổ phải dùng cùng một cơ sở dữ liệu. Cửa ở H phải phân xử giữa các yêu cầu khác nhau, còn F phải phát lại đúng kết quả đã có ngay cả khi A hiện bằng 0. Chấp nhận ở L còn cần đủ nguồn hàng, ưu đãi và điều kiện tiền của mô hình đã chọn; có quyền hạn mức chưa đủ để bỏ các cửa ấy.

Trước khi chuyển ở L, kể cả sau một lượt đối chiếu M, phải xác minh quyền tạm vẫn thuộc đúng ý định, còn hiệu lực và chưa bị giải phóng hoặc chuyển trước đó. Nếu quyền đã hết, kết quả đối chiếu không tự gia hạn: cần đi theo chính sách phục hồi bằng quyền mới hoặc dừng, không nhảy qua cửa cấp quyền chung.

### 5.2. Đủ một phần không đồng nghĩa được tự sửa đơn

Khi chỉ còn một đơn vị hạn mức nhưng khách xin hai, có ba lựa chọn chính sách thường gặp: từ chối toàn yêu cầu; cho khách xác nhận lại một; hoặc hỗ trợ mua một phần theo một cơ chế đã được khách chấp thuận rõ.

Trong bài, cửa hàng **không tự giảm số lượng**. Lời mời mua một phải tính lại giá, ưu đãi, phí và nguồn hàng, rồi có lần xác nhận tương ứng. Không dùng chính mã xác nhận hai chiếc để âm thầm biến thành một và báo “thành công”.

### 5.3. Mất phản hồi không tạo thêm hạn mức

Nếu quyền đã cấp nhưng phản hồi mất, khách không nên phải đoán có được đặt lại không. Luồng phục hồi phải nhận diện lần xác nhận ban đầu và trả một trong các kết quả có nghĩa:

- Đã cấp quyền hoặc đã nhận đơn, kèm đúng tham chiếu được phép xem.
- Đang xử lý, chưa được tạo một lần mua thay thế có tác động mới.
- Đã từ chối và không còn tác động chưa giải quyết.
- Chưa xác định, cần đối chiếu nguồn quyết định trước khi cấp quyền khác.

Thông báo “không tìm thấy trong màn hình này” không đủ làm bằng chứng rằng quyền chưa được cấp ở nơi có thẩm quyền.

## 6. Phối hợp hạn mức với hàng, ưu đãi và thanh toán

### 6.1. Bốn điều kiện khác nhau của một lần mua

| Sổ cần bảo vệ | Phạm vi | Điều không được suy từ sổ khác |
| --- | --- | --- |
| Hạn mức mua | Khách và nhóm hàng trong kỳ | Không còn hạn mức dù kho còn rất nhiều |
| Quyền hàng | Nguồn vật lý hoặc nguồn cam kết hợp lệ | Còn hạn mức nhưng kho đã hết |
| Ưu đãi | Chương trình, mã, lượt và đối tượng | Được mua hàng không đồng nghĩa được dùng lượt mã cuối |
| Thanh toán | Ý định tiền, khoản thu và nghĩa vụ hoàn | Thu được tiền không tự tạo hàng hoặc nới trần mua |

Nếu một giỏ xin hai nhóm hàng thuộc hai giới hạn khác nhau, “giữ hạn mức thành công” cần chỉ rõ thành công toàn bộ hay từng phần. Tránh một kết quả chung che mất việc nhóm A đã giữ nhưng nhóm B thất bại.

### 6.2. Bù phần đã dành khi không thể nhận đơn

Giả sử đã giữ một đơn vị hạn mức nhưng hết hàng trước khi có đủ bằng chứng nhận đơn. Nếu quyết định cuối là không chấp nhận, quyền tạm phải được giải phóng đúng một lần. Tuy nhiên, khi kết quả tạo đơn còn chưa rõ, giải phóng ngay có thể cho phiên khác dùng mất hạn mức của một đơn thực ra đã được nhận.

Vì vậy cần giữ riêng:

1. Quyết định tiếp tục, dừng hoặc chưa rõ của lần mua.
2. Các quyền đã cấp ở từng sổ và trạng thái chuyển vào cam kết.
3. Nghĩa vụ bù cho phần chưa sử dụng và kết quả bù có bằng chứng.
4. Hành vi gửi lại, tác động cũ đến muộn và điều kiện kết thúc hồ sơ.

Một lời nhắn lỗi của giao diện không phải bằng chứng đủ cho mọi bước bù. Khi dừng đã chắc chắn nhưng lệnh giải phóng chưa rõ, không đánh dấu “đã trả hạn mức” chỉ vì đã gửi lệnh.

### 6.3. Tiền đến muộn

Phiên A hết quyền giữ tạm. Một phiên khác của cùng khách có thể dùng phần hạn mức vừa mở; một khách khác có thể chiếm nguồn hàng vật lý vừa được giải phóng. Sau đó hệ thống nhận kết quả lần mua ở phiên A đã trả tiền. Không lấy thời điểm chuyển tiền để tự phục hồi quyền cũ và đẩy quyền hợp lệ mới ra. Hai khách độc lập không sử dụng cùng hạn mức cá nhân chỉ vì cùng mua một sản phẩm.

Phải xác minh lần mua ở phiên A đã được chấp nhận trước đó hay chưa, rồi theo chính sách chọn một hướng: phục hồi bằng các quyền mới còn hợp lệ và đủ đồng ý của khách, hoặc dừng và xử lý tiền. Không đồng thời phục hồi đơn và tạo hoàn toàn phần cho cùng nghĩa vụ mà không có quyết định phân xử.

Đối với COD, việc chưa thu tiền không miễn giới hạn nếu chính sách tính từ lúc nhận đơn. Đơn COD đã được nhận vẫn chiếm C; chỉ trạng thái tiền khác đơn trả trước.

## 7. Kỳ áp dụng, hết hạn và thay đổi chính sách

### 7.1. Ngày lịch và khoảng trượt không giống nhau

“Mỗi ngày” cần múi giờ và ranh giới kỳ. Không dùng ngày trên điện thoại của khách. Đơn lúc gần nửa đêm phải được gán kỳ theo nguồn thời gian và sự kiện đã chọn trong chính sách.

“Trong 24 giờ gần nhất” là phạm vi trượt. Khi một lượng lịch sử rời cửa sổ, cần căn cứ sự kiện đủ điều kiện của chính lượng đó; không đặt toàn bộ lượng khách về 0 vào nửa đêm.

Với đợt CT-12 trong ca chính, dùng một kỳ cố định của chương trình. Không tự thay kỳ chỉ vì phiên cũ hết hạn hoặc khách đã mở giỏ mới.

### 7.2. Quyền tạm đi qua ranh giới kỳ

Một quyền được giữ ở kỳ K1 nhưng xác nhận sau khi sang K2 cần quy tắc rõ: vẫn dùng kỳ đã gắn nếu được phép, hay phải kết thúc quyền cũ và kiểm tra lại theo kỳ mới. Không ghi sử dụng ở cả hai kỳ và cũng không để quyền rơi khỏi cả hai.

Lưu tham chiếu kỳ của quyền và quyết định chuyển loại. Tác vụ hết hạn K1 đến muộn không được giảm C của một đơn K2 khác chỉ vì cùng khách và cùng sản phẩm.

### 7.3. Đổi trần trong lúc đang có quyền

Nếu trần giảm từ ba xuống hai khi khách đã sử dụng ba hợp lệ, không tự xóa một đơn lịch sử để ép công thức. Có thể hiển thị phần đã dùng vượt trần mới và chặn cấp mới, đồng thời áp dụng quy tắc chuyển tiếp đã duyệt.

Nếu tăng trần, không tự phát sinh đơn mới hoặc tự tiếp tục ý định từng bị từ chối. Khách vẫn phải xác nhận lần mua mới và vượt qua kiểm tra hàng, giá, ưu đãi, tiền hiện tại.

Thay đổi chính sách phải có phiên bản và phạm vi hiệu lực; tên chương trình không đủ giải thích vì sao hai quyết định ở hai thời điểm khác nhau đều đúng.

## 8. Ví dụ hoàn chỉnh: ba phiên cùng dùng hạn mức ba chiếc

### 8.1. Dữ kiện và chính sách

Khách Mai có tài khoản `C-MAI`, tham gia đợt `CT-12`. Sản phẩm bình `P-BINH` có màu xanh và trắng; cả hai cộng chung giới hạn ba chiếc/tài khoản trong đợt.

Các giả định của ca:

- Giá mỗi bình là 240.000 đồng, giảm trực tiếp 10% cho từng chiếc, thực trả 216.000 đồng. Không có lượt mã dùng chung hoặc ngưỡng tối thiểu trong ca này.
- Phí giao là 30.000 đồng cho mỗi đơn được xác nhận, không hoàn trong các lần trả của ca.
- Hàng đủ chất lượng ban đầu có năm chiếc, không có quyền của khách khác. Màu và kho được cấp đúng yêu cầu, không có thiếu nguồn trong nhánh chính.
- Trước khi nhận đơn, giữ hạn mức tạm trong năm phút theo thời gian có thẩm quyền. Khi nhận đơn, chuyển đúng lượng giữ vào C.
- Hủy trước bàn giao được cấp lại lượng hạn mức của phần hủy. Trả sau giao không cấp lại hạn mức trong đợt, dù có hoàn tiền và hàng có thể bán lại.
- Khách phải xác nhận lại khi giảm lượng mua; cửa hàng không tự nhận phần còn được phép.

Mai mở ba phiên: tab máy tính S1, điện thoại S2 và tab hỗ trợ S3. Các phiên cùng chủ thể nên cùng dùng phạm vi `C-MAI / CT-12 / P-BINH`.

### 8.2. Hai ý định hai chiếc cạnh tranh

S1 gửi ý định `PI-A`, xin hai chiếc. S2 gửi ý định `PI-B`, cũng xin hai chiếc, dùng mã khác vì đó là một lần xác nhận khác. Ban đầu C = 0, H = 0.

| Mốc | Sự kiện được xác minh | C | H | A | Kết quả nghiệp vụ |
| --- | --- | --- | --- | --- | --- |
| T0 | Hai phiên cùng đọc hạn mức | 0 | 0 | 3 | Chỉ là hai bản tham khảo |
| T1 | PI-A được cấp giữ hai | 0 | 2 | 1 | Có quyền Q-A cho hai chiếc |
| T2 | PI-B xin hai được phân xử | 0 | 2 | 1 | Không cấp; báo chỉ còn khả năng một ở mốc này |
| T3 | Phản hồi PI-A mất, S1 gửi lại | 0 | 2 | 1 | Trả lại Q-A; không cấp quyền thứ hai |
| T4 | PI-A đủ điều kiện và được nhận thành O-A | 2 | 0 | 1 | Chuyển Q-A, tổng chiếm hạn mức vẫn hai |

PI-B không phải bản trùng của PI-A, nhưng vẫn bị chặn vì cùng hạn mức. Nếu PI-B thắng điểm phân xử trước, có thể đảo vai A/B; điều cần kiểm chứng là không có tổng bốn chiếc hợp lệ.

O-A phải thu `2 × 216.000 + 30.000 = 462.000` đồng. Nhận lại thông báo thu của cùng giao dịch không tạo thêm đơn hoặc tăng C từ hai thành bốn.

### 8.3. Xác nhận lại phần còn được phép

Sau khi được giải thích, Mai chủ động xác nhận một chiếc ở S2 bằng `PI-B2`. Đây là phương án mới; không sửa ngầm dữ kiện hai chiếc đã gắn với PI-B.

| Mốc | Sự kiện | C | H | A | Hệ quả |
| --- | --- | --- | --- | --- | --- |
| T5 | PI-B2 được cấp một | 2 | 1 | 0 | Các phiên khác không còn phần để dành |
| T6 | PI-B2 được nhận thành O-B | 3 | 0 | 0 | O-B có một chiếc, thu 246.000 đồng |
| T7 | S3 xin thêm một chiếc với ý định mới | 3 | 0 | 0 | Từ chối vì hết hạn mức, dù kho còn hàng |
| T8 | S2 gửi lại PI-B2 | 3 | 0 | 0 | Trả đúng O-B, không từ chối như một lần mua mới |

Điểm T8 quan trọng: đang hết hạn mức không có nghĩa được trả “bạn không được mua” cho bản gửi lại của đơn đã được chấp nhận. Phản hồi phải phân biệt kết quả của lần xác nhận gốc với khả năng tạo thêm một lần mua mới.

### 8.4. Hai đơn đã giao và một lần trả

O-A giao hai chiếc, O-B giao một chiếc. C vẫn bằng ba, H bằng không. Việc chuyển trạng thái giao không sử dụng thêm ba lần nữa. Sau giao, kho còn hai chiếc của nguồn ban đầu.

Mai trả một chiếc thuộc O-A và được duyệt hoàn đúng giá thực trả 216.000 đồng. Trong chính sách đã chốt, quyền mua không được cấp lại sau giao:

| Chỉ tiêu | Trước trả | Sau hoàn thành công | Căn cứ |
| --- | --- | --- | --- |
| Tổng đã thu hai đơn | 708.000 | 708.000 | 462.000 + 246.000 |
| Tổng đã hoàn | 0 | 216.000 | Một chiếc của O-A theo phân bổ gốc |
| Thu ròng | 708.000 | 492.000 | 708.000 − 216.000 |
| Số chiếc Mai còn giữ | 3 | 2 | Lịch sử giao ba, trả một |
| Hạn mức đã sử dụng C | 3 | 3 | Trả sau giao không cấp lại trong đợt |
| Phần có thể dành mới A | 0 | 0 | Không phụ thuộc tiền hoàn |

Thu ròng 492.000 bằng hàng Mai giữ `2 × 216.000 = 432.000` cộng phí hai đơn 60.000. Không hoàn 240.000 theo giá trước giảm.

Nếu hàng trả kiểm tra đạt, kho có thể tăng lượng bán được từ hai lên ba. Nếu không đạt, chỉ tăng hàng chờ xử lý hoặc hàng không bán được theo kết quả kho. C của Mai đều không đổi. Khách khác có thể đủ quyền mua hàng bán lại; Mai không tự được mua lại trong đợt chỉ vì chính chiếc đó đã quay về kho.

### 8.5. Hồ sơ đầu ra để bàn giao

| Đối tượng | Bằng chứng tối thiểu | Kết quả cuối ca |
| --- | --- | --- |
| Phạm vi hạn mức | C-MAI, CT-12, P-BINH, phiên chính sách | L = 3, C = 3, H = 0 |
| PI-A và Q-A | Chủ thể, yêu cầu hai, kết quả cấp, chuyển O-A | Một quyền chuyển thành sử dụng hai |
| PI-B | Yêu cầu hai và kết quả không cấp | Không có đơn, không có quyền treo |
| PI-B2 và quyền của nó | Xác nhận mới một, chuyển O-B | Một quyền chuyển thành sử dụng một |
| O-A | Hai chiếc, giá và phí đã chốt | Thu 462.000, hoàn một chiếc 216.000 |
| O-B | Một chiếc, giá và phí đã chốt | Thu 246.000, không có hoàn |
| Hồ sơ trả của O-A | Dòng/chiếc nguồn, quyết định và kết quả hoàn | Không cấp lại hạn mức; tiền và chất lượng có bằng chứng riêng |

Bốn lựa chọn thiết kế cần giải thích với các bên:

1. **Cộng xuyên phiên theo chủ thể và đợt:** phiên là nơi gửi yêu cầu, không phải chủ quyền mua, nên S3 không mở thêm hạn mức.
2. **Dành quyền trước khi nhận cam kết:** không để hai bản đọc A = 3 cùng trở thành hai quyết định hai chiếc.
3. **Giữ quan hệ giữa ý định và quyết định:** PI-A gửi lại phải tìm được Q-A hoặc O-A, trong khi PI-B2 là xác nhận mới nên kiểm tra phần còn lại.
4. **Tách hạn mức khỏi dòng tiền và nhập lại:** hoàn 216.000 không sửa lịch sử ba chiếc đã sử dụng theo chính sách; nhập đạt cũng không tự cấp quyền cho Mai.

### 8.6. Các nhánh ngoại lệ độc lập

**Nhánh Q-A hết hạn trước khi nhận đơn:** chỉ khi có bằng chứng phần hai chiếc còn là quyền tạm và chưa chuyển vào O-A, mới giảm H đúng hai. Nếu PI-B sau đó có quyền hợp lệ, kết quả thu muộn của PI-A không được chiếm lại phần ấy. Nhánh này thay thế diễn tiến T4 trở đi, không cộng vào ca đã có O-A.

**Nhánh hủy một chiếc O-A trước bàn giao:** theo chính sách, chỉ một chiếc đủ điều kiện giảm C. Quyết định hủy và chứng từ cấp lại liên kết nhau; gửi lại hủy không tiếp tục giảm C. Đã hoàn tiền nhưng quyết định cấp lại còn lỗi thì hiển thị tác vụ chưa hoàn thành, không cho phép mua thêm dựa trên một câu ghi chú.

**Nhánh mất phản hồi chuyển Q-A vào O-A:** không giải phóng Q-A theo thời hạn cũ khi chuyển quyền đã thành công. Phải xác minh chủ thể đang giữ quyền là đơn hay checkout trước khi xử lý tác vụ cũ.

## 9. Chống lặp, cạnh tranh và các kết quả chưa rõ

### 9.1. Hai tầng chống tác động lặp

Tầng thứ nhất nhận diện cùng một thao tác gửi lại: cùng danh tính và cùng dữ kiện thì trả cùng kết quả, không cấp thêm. Cùng danh tính nhưng dữ kiện đổi phải có kết quả xung đột rõ, không tự coi là mua mới.

Tầng thứ hai bảo vệ bất biến chung giữa các thao tác khác nhau. Hai ý định mới, hai mã giữ khác nhau vẫn không được cùng làm C + H vượt L. Chỉ chống trùng mã yêu cầu mà không phân xử hạn mức chung sẽ bỏ lọt chính tình huống nhiều phiên.

Với cấp lại do hủy, còn cần bảo vệ theo **căn cứ nghiệp vụ**: hai mã thao tác khác nhau cùng nhắm một chiếc đã hủy không được trả hạn mức hai lần. Quan hệ về dòng, phần số lượng và quyết định hủy là bằng chứng quan trọng hơn số lần nhận tin.

### 9.2. Thứ tự đến không phải thứ tự có hiệu lực

| Cạnh tranh | Kết quả cần chốt | Không được làm |
| --- | --- | --- |
| Hai phiên xin phần hạn mức cuối | Tối đa một tập cấp phù hợp trần | Cho cả hai thắng vì đều đọc còn quyền |
| Nhận đơn và hết hạn quyền tạm | Một hướng hiệu lực cho cùng phần quyền | Vừa tăng C vừa nhả H lần hai hoặc giảm nhầm C |
| Hai thao tác hủy cùng phần | Một kết quả cấp lại theo căn cứ | Giảm C hai lần vì mã yêu cầu khác nhau |
| Thay chủ thể và dọn giỏ vãng lai | Một chủ sở hữu có hiệu lực, không sao chép | Quyền đã chuyển vẫn bị tác vụ cũ xóa |
| Giảm trần và yêu cầu đang xử lý | Dùng đúng phiên chính sách hoặc chuyển tiếp đã duyệt | Tự sửa đơn đã nhận để ép về trần mới |

Một thông báo đến muộn có thể chỉ bổ sung lịch sử, nhưng cũng có thể là bằng chứng cần mở ngoại lệ. Không bỏ mọi thông tin cũ chỉ vì đã có nhãn mới hơn; cần phân biệt bản lặp với đính chính có thẩm quyền.

### 9.3. Không giải quyết “chưa rõ” bằng cách mở quyền mới

Khi lệnh giữ hoặc cấp lại không có phản hồi, trạng thái nội bộ nên thể hiện đang chờ đối chiếu với đúng phạm vi và tham chiếu. Thử bằng mã mới có thể tạo quyền thứ hai, còn tự giải phóng có thể làm thiếu quyền của đơn đã được nhận.

Yêu cầu bàn giao cần nêu nguồn kết quả có thẩm quyền, điều kiện thử lại, thời điểm chuyển hỗ trợ và hành vi trong lúc chờ. Người xử lý thủ công phải xem được cả quyền tạm lẫn lượng đã sử dụng, không chỉ tổng ở trang khách.

## 10. Dữ liệu, giao diện và hỗ trợ vận hành

### 10.1. Hợp đồng dữ liệu ở mức nghiệp vụ

Một hồ sơ hạn mức nên đủ để trả lời “vì sao khách còn hoặc hết quyền” mà không đọc toàn bộ đơn từ đầu:

| Nhóm dữ liệu | Nội dung cần giữ | Mục đích |
| --- | --- | --- |
| Phạm vi | Cửa hàng, chủ thể, nhóm sản phẩm, kỳ, chính sách | Không gộp hoặc tách sai tổng |
| Điều kiện | Trần, đơn vị quy đổi, sự kiện sử dụng, quy tắc cấp lại | Giải thích đúng ý nghĩa số đếm |
| Quyền tạm | Lượng cấp, lượng còn hiệu lực, chủ sở hữu, hạn, phiên bản | Xử lý nhiều phiên và tác vụ hết hạn |
| Sử dụng | Đơn/dòng/phần lượng, quyết định nhận, lượng được tính | Truy C về chứng từ cụ thể |
| Cấp lại | Căn cứ hủy hoặc ngoại lệ, phần lượng, người duyệt, kết quả | Không giảm C không rõ lý do |
| Danh tính thao tác | Ý định mua, thao tác giữ/chuyển/nhả, dữ kiện gắn | Phát lại và phát hiện xung đột |
| Đối chiếu | Nguồn có thẩm quyền, trạng thái chưa rõ, lần kiểm tra | Phục hồi mà không cấp thêm |

Không lưu số thẻ hoặc thông tin đăng nhập trong sổ hạn mức. Các định danh thanh toán chỉ cần đủ liên kết tới bản ghi nghiệp vụ được phân quyền riêng.

### 10.2. Thông điệp cho khách

Thông điệp tốt phân biệt được các tình huống:

- “Bạn đã sử dụng ba chiếc trong đợt này; không thể tạo thêm lần mua.”
- “Một chiếc đang được giữ ở phiên khác của bạn; kết quả có thể thay đổi khi quyền đó kết thúc.”
- “Yêu cầu trước đang được xác minh. Hãy xem lại đúng lần đặt, chưa tạo lần mua thay thế.”
- “Bạn đang xem lại đơn O-A đã được nhận; điều này không có nghĩa còn quyền mua thêm.”

Số còn được mua trên màn hình là thông tin tại một mốc, không bảo đảm phần ấy vẫn còn khi khách xác nhận sau đó. Không hứa “được mua chắc chắn” chỉ vì một phép tính giao diện.

Khi từ chối, có thể cung cấp liên kết tới lịch sử đơn của chính khách hoặc quyền đang giữ của họ theo phạm vi an toàn. Không lộ số lượng, đơn hàng hay danh tính người khác khi hệ thống đang dùng một luồng kiểm tra liên quan nhiều tài khoản.

### 10.3. Công cụ hỗ trợ không phải lối đi vòng

Đơn do nhân viên tạo hộ, ứng dụng di động, website và các kênh thuộc cùng chính sách phải cùng đi qua giới hạn. Nhân viên nhập tay không được bỏ kiểm tra vì “đã xác nhận qua điện thoại”.

Nếu cho phép ngoại lệ, phải có quyền riêng, phạm vi lượng và thời hạn, căn cứ phê duyệt và bản ghi tăng quyền hoặc miễn kiểm soát minh bạch. Không sửa thẳng C thành số nhỏ hơn để khách mua tiếp vì sẽ làm mất lịch sử.

## 11. Tiêu chí nghiệm thu theo kết quả quan sát được

Các tiêu chí sau dùng mô hình L, C, H của bài. Mỗi ca kiểm tra số cuối và chứng từ gây tác động, không chỉ kiểm tra thông báo hiển thị.

| Mã | Cho trước / Khi | Kết quả phải chứng minh |
| --- | --- | --- |
| AC-01 | C = 0, H = 0, L = 3; hai ý định độc lập cùng xin hai | Không có hai quyết định cấp hai còn hiệu lực; C + H không vượt ba |
| AC-02 | C = 2, H = 0; khách xin một từ điện thoại và một từ máy tính | Chỉ tổng một đơn vị mới được cấp; không tách hạn mức theo thiết bị |
| AC-03 | Quyền hai chiếc đã cấp nhưng phản hồi mất; gửi lại cùng ý định | Cùng quyền hoặc cùng đơn được trả về; không thêm quyền, giữ hàng hay khởi tạo tiền trùng |
| AC-04 | Cùng mã ý định cũ nhưng đổi lượng hoặc biến thể có ý nghĩa | Kết quả xung đột; không sửa ngầm đơn gốc và không tăng H |
| AC-05 | Đã dùng hai ở màu xanh; xin hai màu trắng cùng nhóm | Kiểm tra cộng chung; không cho vượt vì SKU khác |
| AC-06 | Khách xin hai nhưng chỉ còn một hạn mức | Không tự giảm lượng; phương án một cần xác nhận theo chính sách và kiểm tra lại |
| AC-07 | Giữ hai rồi nhận đơn đúng hai | H giảm hai và C tăng hai; tổng chiếm hạn mức không tăng thêm |
| AC-08 | Đơn đã dùng hai và tác vụ hết hạn quyền tạm cũ đến | Không giải phóng hoặc trừ nhầm lượng đã chuyển vào đơn |
| AC-09 | Hủy một phần đủ điều kiện cấp lại và nhận nhiều thông báo | Chỉ đúng phần được duyệt giảm C một lần, không giảm phần đã giao |
| AC-10 | Trả sau giao trong chính sách không cấp lại, hoàn thành công | Tiền hoàn đúng phân bổ nhưng C và A không tự đổi |
| AC-11 | Quyền đã hết trước khi nhận đơn; thu tiền đến muộn | Không chiếm lại quyền của phiên khác; có quyết định phục hồi hoặc xử lý tiền có bằng chứng |
| AC-12 | Nguồn hàng thất bại sau giữ hạn mức; quyết định dừng đã rõ | Giải phóng đúng phần tạm và theo dõi kết quả; không nhả lại khi nhận tin trùng |
| AC-13 | Chuyển giỏ vãng lai vào tài khoản đã dùng một phần hạn mức | Tổng được đối chiếu, không sao chép quyền; nếu không đủ có kết quả rõ trước chấp nhận |
| AC-14 | Hai phiên nằm hai bên ranh giới kỳ hoặc dùng múi giờ thiết bị khác | Gán kỳ theo chính sách và nguồn thời gian; không rơi hoặc đếm hai kỳ |
| AC-15 | Nhân viên tạo hộ một đơn qua kênh khác | Áp dụng cùng phạm vi hạn mức hoặc có ngoại lệ được duyệt và truy vết |
| AC-16 | Kết quả giữ/cấp lại chưa rõ do gián đoạn | Không tạo quyền mới để đoán; giữ tham chiếu đối chiếu và thông điệp khách không khẳng định sai |

Với kiểm thử đồng thời, cần lưu các yêu cầu đầu vào, thứ tự quyết định có hiệu lực, tham chiếu quyền và diễn tiến C/H. Một ảnh chụp cuối C = 3 chưa chứng minh chưa từng có C + H = 4 rồi mới bù. Tình huống đã chấp nhận vượt mức sau đó hủy một đơn vẫn là vi phạm nếu cam kết ban đầu không được phép vượt.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Hướng sửa |
| --- | --- | --- |
| Lưu lượng đã mua trong phiên trình duyệt | Đổi tab hoặc thiết bị có hạn mức mới | Chốt chủ thể và phạm vi xuyên phiên ở nguồn có thẩm quyền |
| Chỉ cộng đơn đã giao | Khách tạo nhiều đơn chưa giao để vượt trần | Mô tả lượng đơn mở hoặc quyền tạm phải chiếm hạn mức |
| Kiểm tra rồi tạo quyền ở hai bước không có phân xử chung | Hai lần cùng đọc còn đủ và cùng thắng | Yêu cầu kiểm tra–cấp là một quyết định bảo vệ cùng bất biến |
| Cho rằng mã chống trùng đã bảo vệ tổng mua | Hai mã hợp lệ khác nhau vẫn vượt giới hạn | Giữ cả bảo vệ thao tác lặp và bảo vệ tổng giữa các thao tác |
| Cộng giữ tạm và đơn đã chuyển từ chính quyền đó | Khách bị tính hai lần cho một lần mua | Chuyển loại quyền có liên kết, không sao chép lượng |
| Bỏ qua màu hoặc quy cách trong định nghĩa nhóm | Đổi SKU né giới hạn hoặc một hộp bị tính sai | Chốt nhóm hàng và đơn vị quy đổi theo phiên chính sách |
| Hoàn tiền là tự giảm lượng đã dùng | Trả rồi mua lại liên tục dù chính sách không cho | Dùng quyết định cấp lại riêng dựa trên loại hủy/trả và phần lượng |
| Hủy cả dòng để cấp lại dù một phần đã giao | Mở hạn mức cho lượng không được hoàn quyền | Gắn căn cứ cấp lại với phần số lượng thực sự đủ điều kiện |
| Dùng email, địa chỉ hoặc mạng chung như bằng chứng tuyệt đối cùng người | Chặn nhầm hoặc lộ lịch sử tài khoản khác | Chốt mức bảo đảm danh tính, có kiểm tra và giải thích an toàn |
| Giải phóng khi màn hình lỗi nhưng đơn chưa xác minh | Đơn đã nhận mất quyền, phiên khác mua tiếp | Phân biệt thất bại thật với mất phản hồi và đối chiếu trước bù |
| Nhận phần còn lại mà không hỏi khách | Giá, mã, phí hoặc số lượng khác ý định đã xác nhận | Tạo phương án minh bạch và lấy xác nhận lại phù hợp |
| Nhân viên sửa số tổng để “hỗ trợ nhanh” | Không còn giải thích được đơn nào dùng quyền | Ghi ngoại lệ hoặc điều chỉnh có căn cứ, quyền hạn và nhật ký |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ca Mai. Không cộng lịch sử giữa các bài. Hãy tự lập bảng C/H trước khi xem gợi ý.

### Bài 1. Hai phiên, một phần hạn mức cuối

Giới hạn ba chiếc theo tài khoản và sản phẩm trong đợt. Khách đã sử dụng một chiếc, không có quyền tạm. Phiên A xin hai chiếc; phiên B xin hai chiếc bằng một ý định khác. Cả hai đều đọc “còn hai”. Giả sử A được phân xử cấp trước; không cho tự động mua một phần.

Yêu cầu: lập C/H/A sau mỗi quyết định; xác định kết quả của B; mô tả A gửi lại cùng dữ kiện và B đổi yêu cầu còn một nhưng dùng mã cũ. Nêu vì sao khóa nút ở A không giải quyết được cạnh tranh này.

<details>
<summary>Tự đối chiếu bài 1</summary>

Ban đầu C = 1, H = 0, A = 2. A được cấp hai nên C = 1, H = 2, A = 0. B bị từ chối cấp mới, các số giữ nguyên. Nếu A chuyển thành đơn thì C = 3, H = 0, A = 0; không tăng tổng thành năm.

A gửi lại phải nhận cùng kết quả quyền hoặc đơn gốc. B dùng mã đã gắn với dữ kiện hai rồi đổi thành một cần kết quả xung đột theo hợp đồng; không xem đó là phương án được xác nhận hợp lệ. Ngay cả khi B xác nhận mới một đúng cách, hiện vẫn không còn hạn mức. Khóa nút ở A chỉ hạn chế thao tác giao diện, không ngăn B ở một phiên khác.

</details>

### Bài 2. Hủy một phần, trả một phần

Trần bốn chiếc cho toàn đợt. Khách có một đơn bốn chiếc đã được nhận và đã dùng đủ hạn mức; giao hai chiếc, hủy hai trước bàn giao. Chính sách cấp lại lượng hủy trước bàn giao, nhưng không cấp lại lượng trả sau giao. Giá mỗi chiếc 200.000 đồng, giảm trực tiếp 10% từng chiếc, đã thu tiền hàng 720.000 đồng, không có phí hoặc thuế thêm.

Sau khi hủy, khách trả một chiếc đã giao. Các khoản hoàn đều thành công và thông báo hủy được gửi lặp ba lần.

Yêu cầu: tính C và A sau hủy, sau trả; tính tổng hoàn và thu ròng; xác định khách có thể xin thêm tối đa bao nhiêu nếu không có quyền ở nơi khác. Giải thích vì sao số chiếc khách đang giữ không được dùng thay C.

<details>
<summary>Tự đối chiếu bài 2</summary>

Giá thực trả mỗi chiếc là 180.000. Hủy hai cấp lại đúng hai nên C từ bốn xuống hai, H = 0, A = 2. Ba thông báo cùng căn cứ hủy không giảm C thêm. Hoàn do hủy là 360.000 đồng.

Trả một sau giao hoàn thêm 180.000 nhưng không cấp lại quyền, nên C vẫn hai, A vẫn hai. Tổng hoàn 540.000, thu ròng 180.000, đúng một chiếc khách còn giữ. Khách có thể xin thêm tối đa hai tại mốc này nếu không có điều kiện khác; việc cấp vẫn phải kiểm tra lại. Số giữ thực tế là một nhưng C là hai vì chính sách tính cả chiếc đã mua rồi trả trong đợt.

</details>

### Bài 3. Giỏ vãng lai đăng nhập và hai màu tính chung

Chương trình chỉ cho tài khoản đã đăng nhập nhận đơn; trần ba chiếc cộng chung mọi màu P-COC. Tài khoản C-LAN đã dùng hai chiếc màu đỏ. Một giỏ vãng lai giữ hàng vật lý hai chiếc màu xanh nhưng chưa có quyền hạn mức của tài khoản. Khi đăng nhập C-LAN, giao diện đề nghị nhận toàn bộ hai chiếc vì “màu xanh chưa mua”.

Yêu cầu: chỉ ra sai ở chủ thể, nhóm hàng và loại quyền; đề xuất kết quả trước khi nhận đơn; xác định có thể chào phương án nào, có được dùng giữ hàng vật lý làm bằng chứng đủ giới hạn hay không. Không giả định khách đã đồng ý mua bớt.

<details>
<summary>Tự đối chiếu bài 3</summary>

C-LAN còn một đơn vị hạn mức, không phải ba của một phiên mới. Hai màu thuộc cùng nhóm nên lịch sử đỏ phải cộng với xanh. Giữ hàng vật lý chỉ bảo vệ nguồn hàng, không chứng minh quyền mua theo tài khoản.

Không được nhận hai. Có thể từ chối toàn yêu cầu hoặc chào một chiếc theo chính sách, tính lại các điều kiện và lấy xác nhận phù hợp. Phần giữ hàng thừa phải có cách giải phóng theo kết quả, không tự làm đơn một chiếc rồi báo khách thành công. Nếu kết quả chuyển giỏ chưa rõ, chưa được cấp thêm quyền mới chỉ vì đổi danh tính phiên.

</details>

### Bài 4. Bàn giao ca mất phản hồi và hết hạn cũ

Trần hai bộ mỗi tài khoản trong đợt. Khách chưa dùng, có quyền tạm Q1 giữ hai bộ đến mốc D. Trước D, quyết định chấp nhận chuyển Q1 thành đơn O1 đã được ghi nhận, nhưng phản hồi tới điện thoại mất. Sau D, tác vụ dọn cũ xin nhả Q1; tab khác của cùng khách gửi ý định mới xin một bộ. Chính sách tính từ lúc nhận đơn, không cấp lại do lỗi hiển thị.

Giá mỗi bộ 350.000 đồng, không giảm giá; O1 có phí giao 20.000 đồng và đã thu thành công 720.000. Tab điện thoại gửi lại ý định O1; không có hủy hoặc trả được duyệt.

Yêu cầu: lập bảng kết quả cho tác vụ dọn, ý định mới và bản gửi lại; chỉ ra chứng từ cần đọc để phân biệt đã chuyển với chưa rõ; tính C/H/A và nghĩa vụ tiền; viết bốn tiêu chí Given–When–Then bảo vệ hạn mức và không phát sinh hoàn giả.

<details>
<summary>Tự đối chiếu bài 4</summary>

Q1 đã chuyển nên C = 2, H = 0, A = 0. Tác vụ dọn cũ không được cấp lại hai; ý định mới một bị từ chối cấp mới; bản gửi lại nhận đúng O1 đã chấp nhận, không tạo đơn hoặc khoản thu khác. Cần bằng chứng chuyển quyền với tham chiếu O1, phần lượng và phiên bản, không chỉ trạng thái trên điện thoại.

| Thao tác sau D | Kết quả phải trả hoặc ghi nhận | C / H / A sau xử lý |
| --- | --- | --- |
| Tác vụ dọn xin nhả Q1 | Không nhả quyền đã chuyển; tham chiếu quyết định nhận O1 để giải thích | 2 / 0 / 0 |
| Tab khác xin một bằng ý định mới | Từ chối cấp thêm trong cùng phạm vi; không tạo quyền hay đơn mới | 2 / 0 / 0 |
| Điện thoại gửi lại ý định O1 | Phát lại kết quả O1; trạng thái hiện tại có thể trình bày riêng | 2 / 0 / 0 |

Thu 720.000 phù hợp hai bộ 700.000 cộng phí 20.000. Không có căn cứ hủy/hoàn nên nghĩa vụ hoàn bằng 0; phản hồi mất không làm khoản thu trở thành tiền phải hoàn.

- **Given** Q1 đã chuyển vào O1, **When** tác vụ hết hạn Q1 chạy sau D, **Then** C vẫn hai và không tạo bản ghi cấp lại, vì phần quyền không còn là giữ tạm.
- **Given** C = 2 trong trần hai, **When** tab khác xin thêm một bằng ý định mới, **Then** không có quyền mới hoặc đơn mới được nhận, vì mọi phiên cùng dùng phạm vi.
- **Given** ý định gốc đã có O1, **When** điện thoại gửi lại cùng dữ kiện, **Then** phản hồi tham chiếu O1 và thu vẫn 720.000, vì gửi lại không là lần mua mới.
- **Given** không có quyết định hủy/trả hoặc thất bại nhận đơn, **When** hỗ trợ xử lý việc mất phản hồi, **Then** không tự tạo hoàn 720.000 hay giảm C, vì lỗi hiển thị không phải căn cứ thay cam kết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai ý định có hai mã hợp lệ và đều không phải bản gửi lại vẫn có thể cần một điểm phân xử chung?
2. Một hộp ba chiếc và ba chiếc lẻ có nhất thiết sử dụng cùng lượng hạn mức không? Cần căn cứ nào để kết luận?
3. Tại sao “hôm nay” trên thiết bị khách không đủ để xác định lịch sử nào được cộng vào giới hạn mỗi ngày?
4. Nếu trần giảm từ ba xuống hai sau khi khách đã nhận ba chiếc hợp lệ, có được xóa bớt lịch sử để làm C không vượt L không?
5. Vì sao một khoản hoàn thành công chưa đủ để giải thích khách còn được mua bao nhiêu trong đợt?
6. Có được dùng lịch sử một tài khoản khác cùng địa chỉ để chứng minh ngay với khách rằng họ đã hết hạn mức không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Chống gửi lại chỉ bảo vệ tác động của từng danh tính thao tác. Hai ý định độc lập có thể cùng xin phần quyền cuối, nên vẫn cần phân xử việc kiểm tra–cấp trên cùng phạm vi để tổng C + H không vượt trần cho phép.
2. Không thể tự kết luận từ tên hàng. Phải chốt nhóm sản phẩm và đơn vị quy đổi của phiên chính sách; nếu giới hạn theo chiếc thì hộp ba tính ba, còn một chương trình giới hạn theo bộ có thể có quy tắc khác. Hàng tồn vẫn có thể dùng đơn vị riêng và phải giữ được quan hệ quy đổi.
3. Giới hạn cần múi giờ, ranh giới kỳ và sự kiện gán kỳ do chính sách xác định. Đồng hồ hai thiết bị có thể khác nhau; dùng chúng làm căn cứ sẽ khiến một lần mua rơi khỏi tổng hoặc bị tính ở hai kỳ.
4. Không. C phải tiếp tục giải thích các quyết định hợp lệ đã xảy ra. Quy tắc chuyển tiếp cần giữ lịch sử, chặn cấp mới hoặc ghi rõ ngoại lệ; A có thể bị chặn ở 0, nhưng phép chặn không được che việc C vượt trần mới do đổi chính sách chứ không phải do cấp sai lúc đầu.
5. Hoàn là kết quả dòng tiền, còn cấp lại là quyết định quyền theo loại hủy/trả và phần lượng. Theo ca Mai, hoàn 216.000 sau giao không đổi C = 3 hoặc A = 0; nếu là hủy trước bàn giao đủ điều kiện, phải có chứng từ cấp lại riêng và chỉ áp dụng một lần.
6. Không. Cùng địa chỉ chưa chứng minh cùng chủ thể và cũng không cho phép tiết lộ lịch sử tài khoản khác. Cần dùng phạm vi nhận diện đã công bố, kiểm tra theo quyền và cơ chế khiếu nại; phản hồi chỉ cung cấp căn cứ mà người nhận được phép xem.

</details>

## Checklist nghiệm thu

- [ ] Chốt rõ cửa hàng, chủ thể, nhóm hàng, kỳ và phiên chính sách tạo thành một phạm vi dùng chung cho mọi phiên liên quan.
- [ ] Phân biệt giới hạn mỗi dòng/mỗi đơn với giới hạn cộng dồn; cùng lúc có nhiều giới hạn thì kiểm tra đúng từng phạm vi.
- [ ] Lưu đơn vị thương mại và lượng quy đổi; các biến thể thuộc cùng nhóm không tự có thêm hạn mức riêng.
- [ ] Chứng minh hai ý định mới cùng xin phần cuối không tạo tổng C + H vượt trần tại bất kỳ điểm chấp nhận nào, không chỉ ở số dư cuối.
- [ ] Chuyển đúng lượng từ H sang C khi nhận đơn, không cộng cả quyền tạm, dòng cha và các kiện của cùng nghĩa vụ.
- [ ] Bản gửi lại cùng dữ kiện trả đúng quyền hoặc đơn gốc; cùng mã nhưng đổi lượng có kết quả xung đột và không thay cam kết cũ.
- [ ] Chỉ cấp lại lượng hủy đủ điều kiện theo căn cứ dòng/phần lượng, kể cả khi có nhiều mã thao tác hoặc thông báo lặp.
- [ ] Tách hoàn tiền và nhập lại chất lượng khỏi quyết định cấp lại; ca Mai vẫn C = 3 sau hoàn 216.000 và thu ròng 492.000.
- [ ] Đăng nhập hoặc hợp nhất chủ thể đối chiếu lượng đã dùng và đang giữ, không sao chép quyền hoặc để tác vụ cũ nhả quyền đã chuyển.
- [ ] Gán kỳ theo nguồn thời gian có thẩm quyền; quyền qua ranh giới kỳ và thay đổi trần có quy tắc chuyển tiếp truy vết được.
- [ ] Kết quả chưa rõ được đối chiếu trước cấp mới hoặc bù; tiền muộn không chiếm lại quyền hợp lệ của phiên khác.
- [ ] Nhân viên tạo hộ tuân cùng chính sách hoặc có ngoại lệ được duyệt; thông điệp từ chối không lộ dữ liệu tài khoản khác.

## 12. Bản bàn giao ngắn để kiểm tra một yêu cầu mới

Trước khi chốt tính năng “giới hạn mua xuyên nhiều phiên”, bản bàn giao cần trả lời được:

1. Chính xác ai là chủ thể và mọi phiên nào thuộc cùng phạm vi, với mức bảo đảm nhận diện nào?
2. Những sản phẩm, biến thể, quy cách và kỳ nào được cộng chung?
3. C, H và A mang ý nghĩa gì; sự kiện nào cấp, chuyển, cấp lại hoặc không làm đổi lượng?
4. Điểm quyết định nào bảo vệ tổng giữa các ý định khác nhau, ngoài chống gửi lại từng ý định?
5. Khi khách muốn mua bớt, mua thêm hoặc đăng nhập giữa chừng, cần xác nhận lại điều gì?
6. Khi mất phản hồi, tiền tới muộn, hủy một phần hoặc trả hàng, từng sổ hàng–ưu đãi–hạn mức–tiền thay đổi ra sao?
7. Có thể truy số đã dùng về từng đơn và phần số lượng, giải thích từ chối mà không lộ dữ liệu người khác hay không?

Giới hạn mua không nằm trong một nút bấm hoặc một bộ đếm độc lập. Nó là một hợp đồng quyền mua được thực thi nhất quán giữa các phiên, có quan hệ với cam kết đơn và có bằng chứng cho từng lần thay đổi. Hệ thống chỉ đáng tin khi vừa không cho vượt mức, vừa không lấy mất quyền của khách bằng cách đếm lặp, nhả nhầm hoặc diễn giải sai một khoản hoàn.

## Tài liệu tham khảo

1. [Shopify Help Center — Setting up quantity rules and volume pricing in B2B](https://help.shopify.com/en/manual/b2b/catalogs/quantity-pricing): Tra quy tắc số lượng tối thiểu/tối đa theo biến thể trong một đơn để phân biệt với yêu cầu cộng dồn xuyên nhiều đơn, nhiều phiên và toàn kỳ của bài; không coi một giới hạn mỗi đơn là bằng chứng đã bảo vệ trần theo khách.
2. [commercetools — General concepts, Optimistic concurrency control](https://docs.commercetools.com/api/general-concepts#optimistic-concurrency-control): Tra phiên bản tài nguyên và xung đột cập nhật làm ví dụ khi hỏi đội kỹ thuật cách ngăn ghi đè quyết định đồng thời; đây không phải cam kết sẵn có về một sổ hạn mức chung cho nhiều đơn.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra danh tính thao tác gửi lại và so sánh dữ kiện để phân biệt chống tác động lặp với bảo vệ tổng giữa nhiều ý định khác nhau; thời hạn và ngữ nghĩa API của nhà cung cấp không thay chính sách giữ/cấp lại quyền mua của cửa hàng.
