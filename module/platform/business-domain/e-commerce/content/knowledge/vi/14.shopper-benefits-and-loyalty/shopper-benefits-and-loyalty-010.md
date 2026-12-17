# Thực hành theo dõi điểm và quyền lợi qua một đơn giao nhiều đợt

> **Trọng tâm bài học:** Lập lịch điểm theo từng đơn vị thực giao và đối soát quyền đổi điểm, quà cùng hỗ trợ giao qua nhiều đợt nhận và trả hàng. **Nguyên tắc cốt lõi:** Một đơn chỉ tiêu quyền đã chốt một lần; giao, đủ hạn, chấp nhận trả và hoàn tiền là các sự kiện khác nhau, phải truy được tác động riêng mà không cấp hoặc đảo lặp.

## Mục tiêu học tập

- Phân bổ mã và điểm đổi xuống từng đơn vị để tính tiền thực trả, điểm tích tối đa và giới hạn hoàn.
- Lập sổ điểm chờ, khả dụng, đã tiêu và đã đảo theo lịch giao riêng của ba kiện.
- Phân biệt hủy điểm chưa cấp, thu hồi điểm đã cấp và hoàn điểm đổi gốc khi trả một phần.
- Kiểm chứng quyền quà và hỗ trợ giao ở cấp đơn dù kiện giao hoặc hạng hiện tại thay đổi.
- Thiết kế tiêu chí nghiệm thu cho yêu cầu lặp, hai hồ sơ cùng món, mốc chuyển điểm cạnh tranh với trả và khoản hoàn còn chờ.

## 1. Một đơn, nhiều kiện và nhiều thời điểm phát sinh quyền

Khách mua một giỏ hàng nhưng cửa hàng giao thành ba đợt. Một phần hàng đã qua thời hạn chờ cộng điểm, phần khác vừa giao, còn quà tặng đi cùng kiện giữa. Khi khách trả một món, câu hỏi không chỉ là “hoàn bao nhiêu tiền?”. Cần biết số điểm nào đang chờ, số nào đã dùng được, bao nhiêu điểm đổi phải trả lại, suất quà nào bị ảnh hưởng và quyền hỗ trợ giao hàng có bị tính lại hay không.

Sai lầm phổ biến là dùng trạng thái chung của đơn làm câu trả lời cho mọi sổ. Nếu chờ toàn bộ đơn “hoàn tất”, khách nhận đợt đầu có thể bị giữ điểm quá lâu chỉ vì kiện cuối chậm. Nếu cộng toàn bộ điểm khi kiện đầu giao, khách nhận cả điểm cho hàng chưa từng nhận. Nếu mỗi kiện đều được xem như một lần mua, hệ thống có thể cấp nhiều quà, dùng nhiều lượt miễn phí giao hoặc trừ điểm đổi nhiều lần.

Bài này dựng một đơn có ba kiện, một lần đổi điểm, một mã giảm, hỗ trợ phí giao theo hạng và một suất quà. Sau đó theo dõi hai lần trả một phần ở những mốc khác nhau. Mục tiêu của phần thực hành là lập được **sổ quyết định theo từng đơn vị hàng**, rồi tổng hợp lên dòng và đơn mà không biến kiện vận chuyển thành đơn vị sở hữu quyền lợi.

Các chính sách trong ví dụ là giả định nghiệp vụ được công bố rõ để tính toán, không phải quy tắc mặc định của mọi chương trình khách hàng thân thiết. Khi làm dự án thật, thay chính sách bằng quyết định của đơn vị vận hành, không thay các phép tính một cách ngầm định.

## 2. Bộ đề: đơn O-410 với ba lần giao

### 2.1. Dữ kiện khách và quyền trước khi mua

Toàn bộ thời điểm dùng múi giờ UTC+7. Ngày 01/04/2027, khách KH-41 có:

- 20.000 điểm khả dụng trong lô P0, hết hạn cuối ngày 31/12/2027; không có điểm đang giữ hoặc đang chờ.
- Hạng Vàng còn hiệu lực đến trước 00:00 ngày 05/04/2027; sau đó chuyển Bạc.
- Một lượt hỗ trợ phí giao trong tháng 04 chưa dùng. Hạng Vàng được hỗ trợ tối đa 40.000đ nếu tiền hàng xét điều kiện từ 1.000.000đ.
- Không có hồ sơ trả, hoàn, tranh chấp hoặc nghĩa vụ điểm từ giao dịch khác liên quan đến bài.

Một điểm đổi được 10đ giảm tiền hàng. Khách chọn đổi 6.500 điểm, tương đương 65.000đ. Điểm đổi là **một lớp giảm tiền hàng** trong chính sách của bài, không phải khoản tiền thanh toán. Điểm tích mới là một quyền khác, phát sinh sau khi mua; không được dùng số điểm tích dự kiến để bù cho số điểm cần đổi của chính lần mua này.

### 2.2. Giỏ hàng và đơn vị theo dõi

Giá đã gồm các khoản thuế áp dụng; không tính thêm thuế, không có phụ phí khác. Dùng đồng Việt Nam nguyên đơn vị. Các đơn vị hàng có định danh ổn định để theo dõi một phần số lượng trong cùng dòng.

| Dòng | Sản phẩm | Số lượng | Giá mỗi đơn vị | Thành tiền | Định danh đơn vị |
|---|---|---:|---:|---:|---|
| L-A | A | 2 | 300.000đ | 600.000đ | A-1, A-2 |
| L-B | B | 1 | 400.000đ | 400.000đ | B-1 |
| L-C | C | 2 | 150.000đ | 300.000đ | C-1, C-2 |
| L-G | Quà G | 1 | 0đ | 0đ | G-1, gắn quyền QG-410 |
| Tổng hàng mua | | 5 | | 1.300.000đ | Không cộng G vào nền giảm |

Mã M130 giảm đúng 130.000đ trên cả ba dòng hàng mua. Phân bổ theo tỷ trọng giá hàng trước mã: A nhận 60.000đ, B nhận 40.000đ, C nhận 30.000đ; chia đều theo các đơn vị cùng dòng. Không giảm trên phí giao và quà.

### 2.3. Lịch giao dự kiến và giao thực tế của ca chính

Cửa hàng chấp nhận toàn bộ đơn O-410 lúc 13:00 ngày 01/04/2027 và thu đủ tiền trong cùng ngày. Các kiện giao đúng lượng dưới đây; không có giao thất bại trong lịch chính.

| Kiện | Thành phần thực giao | Giao thành công | Mốc đủ thời gian chờ điểm |
|---|---|---|---|
| K1 | A-1 và C-1 | 03/04/2027 10:00 | 10/04/2027 10:00 |
| K2 | B-1 và quà G-1 | 05/04/2027 12:00 | 12/04/2027 12:00, chỉ cho B-1 |
| K3 | A-2 và C-2 | 09/04/2027 16:00 | 16/04/2027 16:00 |

Mốc điểm của mỗi đơn vị là thời điểm giao thành công của **chính đơn vị ấy cộng đủ bảy ngày**, không phải bảy ngày từ lúc tạo đơn hay từ lần giao đầu. Đúng mốc kết thúc được phép xét chuyển điểm nếu không có cản trở. Quà không sinh điểm tích.

Hai lần trả trong lịch chính:

1. Ngày 11/04/2027, C-1 được nhận lại và chấp nhận trả; hoàn tiền thành công cùng ngày.
2. Lúc 09:00 ngày 12/04/2027, A-1 và G-1 được nhận lại, kiểm nhận và chấp nhận theo hồ sơ R-A1; hoàn tiền cho A-1 thành công sau đó. Đây là trước mốc B-1 đủ bảy ngày.

Không có lần dùng điểm mới trong lịch chính. Các biến thể điểm đã tiêu tiếp, trả trước khi đủ bảy ngày, hàng thiếu và thông báo đến muộn sẽ được xét thành **nhánh độc lập**, không cộng thêm vào lịch trên.

## 3. Chốt chính sách trước khi điền sổ

### 3.1. Bốn quyền có bốn nền tính khác nhau

| Đối tượng | Căn cứ và cách tính | Mốc chốt hoặc phát sinh | Điều không được suy ra |
|---|---|---|---|
| Mã M130 | Giảm 130.000đ trên hàng mua; bản phân bổ theo đơn vị đã lưu | Chấp nhận đơn | Không hoàn 130.000đ thêm ngoài giá trị thực trả khi trả hết |
| Điểm đổi | 6.500 điểm thành 65.000đ giảm; phân bổ theo tiền hàng sau mã | Giữ trước chấp nhận, trừ khi chấp nhận thành công | Không trừ lại cho mỗi kiện |
| Điểm tích | Lấy phần nguyên của tiền hàng sau mã và điểm đổi, chia 1.000đ, tính riêng mỗi đơn vị | Giao thành công tạo chờ; đủ bảy ngày mới xét khả dụng | Không tích trên phí giao hoặc giá tham khảo quà |
| Hỗ trợ phí giao | Kiểm tra hạng và ngưỡng 1.000.000đ trên tiền hàng sau M130, trước điểm đổi | Chấp nhận đơn | Không kiểm tra lại theo hạng Bạc lúc giao K2 |
| Quà G | Một suất trên đơn nếu tiền hàng sau M130, trước điểm đổi từ 1.000.000đ | Cam kết lúc chấp nhận, giữ một G thật để thực hiện | Không có một suất mới cho mỗi kiện hoặc mỗi mốc cộng điểm |

Bảng có năm đối tượng vì lớp mã giảm cũng phải được lưu, dù trọng tâm theo dõi là điểm và quyền lợi. “Còn bao nhiêu điểm” không đủ để giải thích số tiền hoàn hoặc việc khách phải gửi lại quà.

### 3.2. Phí giao và việc chia kiện

Phí giao niêm yết cho đơn theo địa chỉ đã chốt là 50.000đ. Khách được hỗ trợ 40.000đ, còn trả 10.000đ. Cửa hàng chủ động chia ba kiện từ nhiều kho; chi phí giao nội bộ tăng không làm phát sinh ba khoản phí hay ba lượt hỗ trợ đối với khách.

Sau khi giao đủ, hai lần trả tự nguyện trong ca chính không hoàn 10.000đ phí giao đã thực hiện, không truy thu lại 40.000đ đã hỗ trợ và không hoàn lượt tháng vì đơn vẫn có hàng được giữ. Đây là **chính sách bài đã chốt**, không phải quy luật phải áp dụng cho mọi trường hợp hủy toàn bộ hoặc lỗi bên bán.

### 3.3. Trả hàng và hoàn điểm

- Tiền hoàn của hàng trả lấy từ phần tiền hàng sau cả hai lớp giảm đã chốt cho đúng đơn vị. Không dùng giá niêm yết, không tính lại giá theo hạng hiện tại.
- Điểm đổi phân bổ cho đơn vị trả được hoàn đúng số điểm, không đổi số đó thành tiền mặt. Trong ca này lô P0 còn hiệu lực, điểm trả lại giữ hạn 31/12/2027 và liên kết về lần trừ gốc.
- Điểm tích của đơn vị trả không còn được hưởng. Nếu còn chờ thì hủy chờ; nếu đã khả dụng thì ghi điều chỉnh thu hồi đúng số đã cấp. Chỉ chọn một cách theo trạng thái thực tế tại lúc ghi nhận.
- Khi tiền hàng xét quà của hàng khách còn giữ xuống dưới 1.000.000đ do trả tự nguyện, quyền QG-410 mất điều kiện. Nếu G đã giao, khách được báo và chọn phương án theo chính sách. Ca chính chọn trả lại G, đã được kiểm nhận; không khấu trừ giá tham khảo của G vào tiền hoàn.
- Nếu khách không trả được G, cần một phương án được công bố và chấp thuận riêng. Không tự biến G giá 0đ thành hàng đã bán giá khác chỉ để làm phép trừ.
- Thời điểm chấp nhận trả hàng là căn cứ đảo quyền của đơn vị. Thời điểm nhận thành công tiền hoàn là căn cứ hoàn thành nghĩa vụ tiền. Hai mốc có thể khác nhau; giao diện phải cho thấy còn khoản nào đang xử lý.

### 3.4. Trạng thái chờ xử lý phải được định nghĩa

Một yêu cầu trả mới tạo nhưng chưa đủ bằng chứng không tự xóa điểm đã có. Theo chính sách bài, khi hồ sơ đã được chấp nhận xem xét đối với một đơn vị chưa đủ bảy ngày, quyền chuyển điểm của đơn vị ấy được **tạm treo để xét**, không được âm thầm chuyển khả dụng trong khi tranh chấp đang mở. Nếu hồ sơ bị bác, xét lại theo mốc giao gốc; không bắt khách chờ thêm bảy ngày từ ngày bác.

Nếu đơn vị đã được chấp nhận trả thì loại vĩnh viễn khỏi quyền tích của giao dịch, kể cả thông báo “đã giao” được gửi lại sau đó. Các câu chuyện ở đây chỉ nêu tác động nghiệp vụ cần có; không yêu cầu người học chọn công nghệ lưu hàng đợi hay cơ sở dữ liệu.

## 4. Tự lập sổ tiền theo từng đơn vị trước khi xem diễn biến

Người học nên tự giải ba câu hỏi: tổng khách phải trả là bao nhiêu, mỗi đơn vị gắn bao nhiêu điểm đổi, và điểm tích tối đa của toàn đơn là bao nhiêu? Sau đó đối chiếu bảng dưới.

### 4.1. Phân bổ M130 và 65.000đ đổi điểm

Sau M130, tiền hàng là 1.170.000đ. Đổi điểm giảm 65.000đ theo tỷ trọng số tiền này. Vì mọi dòng nhận M130 cùng tỷ lệ 10%, phân bổ đổi điểm cũng đúng tỷ trọng giá hàng gốc trong ca này.

| Đơn vị | Trước giảm | M130 | Sau M130 | Điểm đổi đã dùng | Giá trị đổi | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|---:|
| A-1 | 300.000đ | 30.000đ | 270.000đ | 1.500 | 15.000đ | 255.000đ |
| A-2 | 300.000đ | 30.000đ | 270.000đ | 1.500 | 15.000đ | 255.000đ |
| B-1 | 400.000đ | 40.000đ | 360.000đ | 2.000 | 20.000đ | 340.000đ |
| C-1 | 150.000đ | 15.000đ | 135.000đ | 750 | 7.500đ | 127.500đ |
| C-2 | 150.000đ | 15.000đ | 135.000đ | 750 | 7.500đ | 127.500đ |
| Tổng | 1.300.000đ | 130.000đ | 1.170.000đ | 6.500 | 65.000đ | 1.105.000đ |

```text
Tiền hàng trước giảm                   1.300.000đ
Trừ M130                                 130.000đ
Trừ giá trị 6.500 điểm                     65.000đ
Tiền hàng phải trả                     1.105.000đ
Cộng phí giao khách chịu                  10.000đ
Tổng thực thu                          1.115.000đ
```

Không cộng 65.000đ lần nữa vào “nguồn đã thanh toán” khi tính tiền đã thu. Số tiền thực thu của bài là 1.115.000đ, không phải 1.180.000đ. Điểm đổi có sổ riêng để khi trả hàng biết khôi phục bao nhiêu điểm.

### 4.2. Vì sao điểm tích là 1.104, không phải 1.105?

| Đơn vị | Nền tích đã chốt | Phép tính theo đơn vị | Điểm tích tối đa |
|---|---:|---|---:|
| A-1 | 255.000đ | Phần nguyên của 255.000 / 1.000 | 255 |
| A-2 | 255.000đ | Phần nguyên của 255.000 / 1.000 | 255 |
| B-1 | 340.000đ | Phần nguyên của 340.000 / 1.000 | 340 |
| C-1 | 127.500đ | Phần nguyên của 127.500 / 1.000 | 127 |
| C-2 | 127.500đ | Phần nguyên của 127.500 / 1.000 | 127 |
| Tổng | 1.105.000đ | Cộng kết quả năm đơn vị | 1.104 |

Lấy phần nguyên sau khi cộng cả đơn sẽ ra 1.105, nhưng **không phải cách tính của chính sách bài**. Một điểm chênh không phải lỗi làm tròn tùy ý; đó là khác biệt về đơn vị tính. Phải giữ lựa chọn này nhất quán ở giỏ, đơn, lịch cộng, đối soát và trả một phần.

Nếu chương trình thật quy định làm tròn trên toàn đơn, cần một bản phân bổ 1.105 điểm xuống các đơn vị theo quy tắc phần dư ổn định. Không được vừa cấp tổng theo đơn vừa thu hồi theo công thức từng đơn vị của bài này.

## 5. Từ chấp nhận đơn đến ba lần giao

### 5.1. Chấp nhận đúng một lần

Trước chấp nhận, hệ thống kiểm tra 20.000 điểm khả dụng và giữ 6.500 điểm cho ý định I-410. Trong thời gian giữ hợp lệ:

```text
Số điểm còn sở hữu trước tiêu dùng       20.000
Điểm bị giữ cho I-410                     6.500
Khả dụng để dùng ở nơi khác              13.500
```

Khi toàn bộ điều kiện đặt hàng được chấp nhận, giữ 6.500 điểm chuyển thành lần trừ duy nhất TD-410. Không ghi cả “trừ vì giữ” và “trừ vì chấp nhận”. Sau chấp nhận còn 13.500 điểm sở hữu khả dụng, không còn giữ của I-410. Đồng thời lưu bản giá, bản phân bổ M130, 6.500 điểm theo đơn vị, căn cứ Vàng, một lượt hỗ trợ giao và một quyền QG-410.

Việc chấp nhận phải bao gồm kết quả giữ được toàn bộ hàng và G theo chính sách bài. Nếu chỉ còn một B nhưng hai người cùng mua, không được để cả hai cùng có đơn đã cam kết rồi mới phát hiện không đủ hàng. Nếu bước chấp nhận thất bại, phải có kết quả rõ ràng về các giữ tạm được giải phóng; chưa thể coi số điểm đã tiêu của đơn thành công.

Khách gửi lại I-410 do không thấy phản hồi phải nhận lại O-410 hoặc trạng thái đang xử lý của chính ý định đó. Không phát sinh đơn thứ hai, lần trừ điểm thứ hai, lượt hỗ trợ thứ hai hoặc quà thứ hai.

### 5.2. Giao K1: chỉ phần đã giao có lịch điểm

K1 giao A-1, C-1 ngày 03/04 lúc 10:00:

- Tạo quyền chờ 255 điểm cho A-1 và 127 điểm cho C-1; tổng chờ 382.
- Khả dụng vẫn 13.500; 382 chưa được dùng để đặt đơn khác.
- Không tạo lịch cho A-2, B-1 hoặc C-2 chỉ vì đơn đã có một kiện thành công.
- Không tính lại 6.500 điểm đổi dựa trên giá trị K1. Sự phân bổ chỉ giúp đối soát, không biến K1 thành giao dịch đổi điểm mới.
- Mốc xét của hai đơn vị là 10/04 lúc 10:00. Đổi trạng thái đơn chung không được đẩy mốc này sang sau khi K3 giao.

### 5.3. Giao K2 khi khách đã xuống hạng

K2 giao B-1 và G-1 ngày 05/04 lúc 12:00, sau khi khách chuyển Bạc. Chỉ tạo 340 điểm chờ cho B-1. Tổng đang chờ là 722. G được đánh dấu thực hiện đối với QG-410 đã cam kết, không phải tạo một quyền mới theo hạng hiện tại.

Không thu thêm 40.000đ vì hiện tại là Bạc. Mốc xét Vàng của đơn là lúc chấp nhận ngày 01/04. Không cấp một lượt miễn phí giao mới cho K2, cũng không trừ lại lượt tháng thứ hai. Nếu màn hình của kho hiển thị “khách Bạc” hiện tại, phải phân biệt với căn cứ Vàng đã chốt của đơn.

### 5.4. Giao K3 và tổng điểm chờ

K3 giao A-2, C-2 ngày 09/04 lúc 16:00, thêm 382 điểm chờ. Lúc này đã giao đủ hàng, tổng điểm chờ 1.104, khả dụng vẫn 13.500. Việc đơn đủ điều kiện đóng vận hành không đồng nghĩa cả 1.104 điểm đã hết thời gian chờ.

Ngày 10/04 lúc 10:00, A-1 và C-1 đủ bảy ngày, không có hồ sơ cản trở. Chuyển 382 từ chờ sang khả dụng:

```text
Khả dụng mới           13.500 + 382 = 13.882
Đang chờ còn lại         1.104 - 382 = 722
```

Chuyển trạng thái không phải tạo thêm lần cấp mới ngoài quyền theo đơn vị. Nếu tác vụ xét chạy lại, khả dụng vẫn 13.882, không tăng thêm 382.

## 6. Hai lần trả một phần và ba loại điều chỉnh

### 6.1. Trả C-1 sau khi điểm của C-1 đã khả dụng

Ngày 11/04, C-1 được chấp nhận trả. Theo bản gốc, C-1 gắn tiền thực trả 127.500đ, 750 điểm đổi và 127 điểm tích.

| Sổ | Điều chỉnh của R-C1 | Kết quả phải giữ |
|---|---|---|
| Tiền | Duyệt và thực hiện hoàn 127.500đ | Không hoàn 150.000đ, không hoàn thêm 7.500đ bằng tiền |
| Điểm đổi | Khôi phục 750 điểm của TD-410 | Đúng lô và hạn còn hiệu lực, không gọi đây là điểm tích mới |
| Điểm tích | Thu hồi 127 đã khả dụng | Không hủy một khoản chờ không còn tồn tại |
| Quà | Nền xét còn 1.035.000đ | Vẫn đủ ngưỡng, khách giữ G hợp lệ |
| Phí giao | Không đổi theo chính sách bài | Vẫn một lượt đã dùng; không hoàn phí 10.000đ |

```text
Khả dụng trước R-C1                       13.882
Hoàn điểm đổi của C-1                       +750
Thu hồi điểm tích của C-1                   -127
Khả dụng sau R-C1                         14.505
Điểm chờ vẫn còn                            722
```

Nền xét quà là 1.170.000 − 135.000 = 1.035.000đ. Không lấy tiền mặt còn giữ sau hoàn làm nền xét quà, vì nền đã quy định là tiền hàng sau M130, trước điểm đổi, không gồm phí giao.

Tổng tiền hoàn thành công là 127.500đ; cửa hàng giữ ròng 987.500đ. Số này còn chứa phí giao 10.000đ, nên không dùng trực tiếp để kết luận ngưỡng quà.

### 6.2. Trả A-1 làm mất điều kiện quà

Lúc 09:00 ngày 12/04, A-1 được chấp nhận trả. Đây là lần trả mới cho đơn vị khác, không phải gửi lại R-C1. Nền xét quà tiếp tục giảm thêm 270.000đ:

```text
Sau trả C-1             1.035.000đ
Trừ nền A-1               270.000đ
Còn để xét quyền G        765.000đ < 1.000.000đ
```

QG-410 không còn điều kiện do trả tự nguyện. G-1 đã giao ở K2 nên không thể chỉ xóa dòng quà khỏi đơn và coi như xong. Hồ sơ phải thể hiện một nghĩa vụ nhận lại G hoặc phương án khác đã được chấp thuận. Ca chính có G-1 gửi cùng A-1, kiểm nhận chấp nhận; đóng nghĩa vụ nhận lại đúng G-1. G vào khu kiểm tra phù hợp, không tự đưa ngay vào lượng có thể hứa bán.

Tiền hoàn A-1 là 255.000đ. G giá 0đ không sinh tiền hoàn; vì G được trả lại hợp lệ, không có khoản khấu trừ hoặc thu thêm nào trong ca chính. Quyền hỗ trợ phí giao vẫn giữ nguyên theo điều khoản ở mục 3.

```text
Khả dụng trước R-A1                       14.505
Hoàn điểm đổi của A-1                     +1.500
Thu hồi điểm tích của A-1                   -255
Khả dụng sau R-A1                         15.750
Điểm chờ của B-1, A-2, C-2                   722
```

Cả 255 điểm của A-1 và 127 điểm của C-1 đều đã khả dụng trước khi trả, nên hai lần thu hồi tổng cộng 382. Không xóa thêm 382 khỏi số chờ 722. Số chờ lúc này chỉ thuộc B-1, A-2, C-2.

### 6.3. Các mốc điểm còn lại vẫn thuộc đúng đơn vị

Ngày 12/04 lúc 12:00, B-1 đủ bảy ngày và không bị trả. Chuyển 340 điểm khả dụng: 15.750 + 340 = 16.090; chờ còn 382.

Ngày 16/04 lúc 16:00, A-2 và C-2 đủ bảy ngày: chuyển 382 khả dụng. Kết thúc ca chính, khả dụng là **16.472**, chờ bằng 0, giữ bằng 0. Không vì A-1 cùng sản phẩm A đã trả mà hủy cả điểm của A-2.

## 7. Ví dụ hoàn chỉnh: sổ O-410 từ chấp nhận đến kết thúc quyền

Đầu vào của sản phẩm mẫu là năm đơn vị và G-1 ở mục 2, bộ chính sách mục 3, phân bổ mục 4, ba lần giao và hai lần trả ở mục 5–6. Đầu ra bàn giao cho đội nghiệp vụ gồm sổ theo thời điểm bên dưới, bảng đối chiếu hàng/tiền/quyền, quy tắc quyết định và tiêu chí Given–When–Then. Đây là một lịch sử liên tục từ I-410 đến sau 16/04; không ghép số dư của các nhánh độc lập vào sổ.

### 7.1. Diễn biến điểm

Bảng này phản ánh sau khi từng thao tác nghiệp vụ nêu ở cột đầu đã hoàn thành. Khoản hoàn tiền có thể đang chờ ở thời điểm trung gian mà không đổi các số điểm đã điều chỉnh hợp lệ.

| Mốc | Trừ điểm đổi lũy kế | Hoàn điểm đổi lũy kế | Điểm tích đã chuyển khả dụng lũy kế | Thu hồi điểm tích lũy kế | Đang chờ | Khả dụng |
|---|---:|---:|---:|---:|---:|---:|
| Trước O-410 | 0 | 0 | 0 | 0 | 0 | 20.000 |
| Chấp nhận và trừ TD-410 | 6.500 | 0 | 0 | 0 | 0 | 13.500 |
| Giao K1 | 6.500 | 0 | 0 | 0 | 382 | 13.500 |
| Giao K2 | 6.500 | 0 | 0 | 0 | 722 | 13.500 |
| Giao K3 | 6.500 | 0 | 0 | 0 | 1.104 | 13.500 |
| 10/04, K1 đủ bảy ngày | 6.500 | 0 | 382 | 0 | 722 | 13.882 |
| 11/04, chấp nhận R-C1 | 6.500 | 750 | 382 | 127 | 722 | 14.505 |
| 12/04 09:00, R-A1 và G | 6.500 | 2.250 | 382 | 382 | 722 | 15.750 |
| 12/04 12:00, B-1 đủ bảy ngày | 6.500 | 2.250 | 722 | 382 | 382 | 16.090 |
| 16/04 16:00, K3 đủ bảy ngày | 6.500 | 2.250 | 1.104 | 382 | 0 | 16.472 |

Công thức cuối ca, với giả định không giao dịch điểm khác:

```text
20.000 - 6.500 + 2.250 + 1.104 - 382 = 16.472 điểm

Điểm tích ròng còn hưởng = 1.104 - 382 = 722
                         = A-2 255 + B-1 340 + C-2 127

Điểm đổi còn tiêu dùng = 6.500 - 2.250 = 4.250
                       = A-2 1.500 + B-1 2.000 + C-2 750
```

“Đã chuyển khả dụng lũy kế” không phải số đang được giữ lại sau thu hồi. Một báo cáo chỉ cộng lịch sử cộng mà bỏ lịch sử đảo sẽ cho cảm giác đã tặng quá nhiều điểm. Ngược lại, sửa trực tiếp bản cộng gốc thành 0 làm mất giải thích vì sao khách từng có thể dùng số điểm đó.

### 7.2. Đối soát hàng, tiền và quyền lợi

| Hạng mục cuối ca | Kết quả | Đối chiếu |
|---|---|---|
| Hàng mua khách giữ | A-2, B-1, C-2 | Ba đơn vị, không gồm hai món đã nhận trả |
| Nền xét quà của hàng giữ | 765.000đ | 270.000 + 360.000 + 135.000 |
| Điểm đổi còn dùng | 4.250 điểm = 42.500đ | 765.000 − 42.500 = 722.500đ tiền hàng |
| Tiền hàng còn giữ | 722.500đ | 255.000 + 340.000 + 127.500 |
| Phí giao khách chịu | 10.000đ | Không hoàn trong ca chính |
| Tiền ròng còn giữ | 732.500đ | 1.115.000 − 127.500 − 255.000 |
| Tổng hoàn thành công | 382.500đ | Hai nghĩa vụ, không gồm giá tham khảo G |
| Điểm tích ròng | 722 | Tính theo đơn vị, không lấy phần nguyên của tổng 722.500 rồi bỏ nguồn |
| Quà QG-410 | Mất điều kiện và đã nhận lại G-1 | Không còn nghĩa vụ nhận lại mở, không có suất mới |
| Lượt hỗ trợ phí giao tháng 04 | Một lượt đã dùng | Không trừ ba lượt và không hoàn vì còn đơn hàng giữ |

Trùng hợp điểm tích ròng 722 cũng bằng phần nguyên của 722.500 / 1.000 ở kết quả cuối không cho phép đổi công thức. Ở thời điểm trước trả, hai phương pháp đã chênh một điểm; ở giỏ khác có thể chênh nhiều hơn.

### 7.3. Bộ quyết định có thể dùng để đặc tả

| Sự kiện được xác nhận | Quyết định phải chốt | Đầu ra và dấu vết cần kiểm chứng |
|---|---|---|
| Chấp nhận I-410 | Đủ hàng, G, lượt giao và điểm; tiêu đúng một lần | O-410 liên kết TD-410; 6.500 điểm tiêu, khả dụng 13.500; một QG-410 và một lượt tháng |
| Giao một đơn vị | Chỉ tạo chờ cho đúng lượng nhận thật | Lịch gắn đơn vị, bằng chứng giao và mốc cộng bảy ngày; không tính từ ngày tạo đơn |
| Đủ hạn chuyển | Chưa trả, chưa chuyển và không bị treo | Một lần chuyển từ chờ sang khả dụng; giữ liên kết về quyền tích đã tạo, không cấp mới ngoài hạn mức |
| Chấp nhận R-C1 | C-1 đã có 127 khả dụng | Một hoàn điểm đổi +750, một thu hồi −127 và một nghĩa vụ tiền 127.500đ; quà vẫn đủ nền 1.035.000đ |
| Chấp nhận R-A1 và kiểm nhận G | A-1 đã có 255 khả dụng; nền cộng gộp còn 765.000đ | Một hoàn điểm đổi +1.500, một thu hồi −255, một nghĩa vụ tiền 255.000đ và một lần nhận G; không hoàn giá quà |
| Hoàn tiền có kết quả | Phân biệt chờ, thành công và thất bại xác định | Khi đang chờ vẫn giữ phần hạn mức đã duyệt; khi thành công ghi một lần, không chạy lại các bút toán điểm đã xong |
| Đóng đối soát | Khớp hàng giữ với tiền, điểm và quyền cấp đơn | Khả dụng 16.472; chờ/giữ 0; hoàn tiền 382.500đ; ròng 732.500đ; không còn nghĩa vụ nhận G mở |

Bộ quyết định không cho phép chỉ ghi “R-A1 hoàn tất” mà thiếu kết quả tiền hay điểm. Nếu A-1 đã được chấp nhận trả và điểm đã đảo nhưng ngân hàng còn chờ, màn hình phải cho biết riêng: tiền 255.000đ đang thực hiện; điểm +1.500/−255 đã ghi; G đã kiểm nhận. Gửi lại R-A1 chỉ tiếp tục phần còn thiếu.

**Bốn lý do thiết kế:**

1. **Đơn vị hàng làm khóa đối soát:** A-1 và A-2 cùng dòng nhưng khác ngày giao; dùng cả dòng A sẽ làm mất lịch 255 điểm của món khách còn giữ. Kiện chỉ gom hiện vật để giao, không sở hữu điểm hay quà.
2. **Bản phân bổ lịch sử thay cho tính lại toàn đơn:** 127.500đ và 750 điểm của C-1 được xác định từ lúc chấp nhận; hạng Bạc ngày giao không được viết lại giá hay 40.000đ hỗ trợ đã chốt. Cách này giữ nhất quán cả khi chỉ trả một đơn vị.
3. **Tách quyền chờ, điểm đã cấp và điểm đổi:** Cùng một hồ sơ có thể khôi phục điểm đã dùng nhưng thu hồi điểm mua hàng. Hai nguồn +750/−127 phải tồn tại riêng để giải thích 623 điểm ròng; hủy chờ không được dùng thay thu hồi đã cấp.
4. **Một quyền cấp đơn và các nghĩa vụ có trạng thái riêng:** QG-410 không tăng vì có ba kiện; hạn mức hoàn vẫn bị chiếm khi ngân hàng đang xử lý. Điều này ngăn vừa cấp quà lặp vừa hoàn tiền lặp khi có hai nhân viên hoặc kết quả đến lại.

### 7.4. Given–When–Then và nhánh biên của sản phẩm mẫu

| Mã | Given — dữ kiện trước xử lý | When — sự kiện | Then — kết quả quan sát được |
|---|---|---|---|
| CS-G1 | KH-41 có 20.000 điểm, I-410 đủ hàng/quà/lượt | Chấp nhận và gửi lại cùng I-410 | Một O-410, tiêu 6.500 điểm một lần; khả dụng 13.500; cùng bản giá và quyền cho mọi lần phản hồi |
| CS-G2 | Chỉ K1 đã giao | Nhận hai thông báo khác mã về cùng A-1/C-1 | Chỉ 382 chờ, mốc 10/04 10:00; không thêm lịch cho K2/K3 |
| CS-G3 | Ba kiện đã giao, không có hồ sơ cản trở K1 | Đến 10/04 10:00 và tác vụ chạy lại | Chuyển đúng 382; khả dụng 13.882, chờ 722; lần chạy lại không tăng số |
| CS-G4 | CS-G3 và C-1 đã được chấp nhận trả ngày 11/04 | Ghi hai điều chỉnh điểm của R-C1 | +750 điểm đổi, −127 điểm tích; khả dụng 14.505; nghĩa vụ tiền 127.500đ độc lập; quà còn đủ ngưỡng |
| CS-G5 | R-C1 đã chốt, A-1/G-1 được chấp nhận ngày 12/04 09:00 | Ghi R-A1 và kiểm nhận G | Khả dụng 15.750, chờ B-1/A-2/C-2 vẫn 722; một nghĩa vụ hoàn 255.000đ; G đã nhận lại, không sinh tiền quà |
| CS-G6 | Hai nghĩa vụ hoàn đã hoàn thành, các món giữ không bị trả | Đủ hạn B-1 rồi A-2/C-2 | Khả dụng cuối 16.472, chờ/giữ 0; tiền ròng 732.500đ; đúng một lượt hỗ trợ đã tiêu |
| CS-G7 | Nhánh riêng: hồ sơ C-1 được xét ngày 08/04, A-1 không bị vướng | Chấp nhận trả C-1 ngày 08/04 rồi đến hạn K1 | A-1 vẫn chuyển 255; C-1 hủy 127 chờ chứ không thu hồi chưa cấp; không khởi tạo lại điểm khi tin K1 đến muộn |
| CS-G8 | R-A1 đã được duyệt 255.000đ, điểm/G đã xử lý, ngân hàng chưa trả kết quả | Một nhân viên khác yêu cầu hoàn lại A-1 | Phản hồi hồ sơ và nghĩa vụ đang chờ; không tạo thêm 255.000đ, +1.500 hay −255; kết quả thành công lặp chỉ ghi một lần |

**Nhánh biên có số để tự đối chiếu:** CS-G7 thay lịch trả C-1 bằng ngày 08/04, không có R-A1, như mục 8.1. Trước 10/04 10:00, sau K3 giao và khôi phục 750 điểm đổi, khả dụng là 14.250, chờ 977. Đúng hạn chỉ chuyển A-1 255, được khả dụng 14.505 và chờ 722; C-1 không bao giờ có 127 đã cấp trong nhánh này. Nếu hồ sơ chỉ mới treo rồi bị bác, không dùng các số “đã trả” trên: phải xét lại quyền C-1 theo mốc giao gốc và thực trạng riêng của nhánh bác.

Nhánh giữ đã hết hạn và có tiền đến muộn ở mục 9.4 bắt đầu trước chấp nhận, không nối sau O-410 đã thu đủ. Không lấy số 1.115.000đ ở sổ chính làm bằng chứng có tiền trong nhánh đó; nghĩa vụ trả lại chỉ dựa trên khoản thực nhận được xác minh.

## 8. Biến thể độc lập để phát hiện yêu cầu còn thiếu

### 8.1. C-1 được trả trước khi điểm đủ bảy ngày

Thay riêng mốc trả C-1 bằng 08/04, giữ lịch giao và đủ hạn ở mục 2; không có R-A1 hay giao dịch điểm khác trong nhánh này. Khi C-1 được chấp nhận trả, hủy 127 điểm chờ của C-1, không ghi thu hồi 127 từ khả dụng. Hoàn 750 điểm đổi và duyệt tiền 127.500đ vẫn dựa trên cùng bản gốc.

Ngày 10/04, chỉ A-1 được chuyển 255 điểm. Thông báo giao K1 gửi lại không được tạo lại 127 điểm chờ đã hủy. Nếu hồ sơ mới đang được xét chứ chưa chấp nhận trả, chỉ treo quyền chuyển của C-1; A-1 vẫn đủ điều kiện chuyển đúng hạn.

### 8.2. Khách đã dùng hết điểm tích trước khi bị thu hồi

Trong một ca khác, khách đã dùng điểm vào đơn mới trước khi C-1 bị chấp nhận trả. Không được giả vờ “thu hồi thành công 127 điểm” nếu số khả dụng không đủ. Chính sách cần chọn và công bố cách xử lý, chẳng hạn ghi nghĩa vụ điểm cần bù và chặn đổi mới đến khi bù đủ; phần điểm phát sinh sau được phân bổ bù theo quy tắc rõ.

Ví dụ độc lập: ngay trước điều chỉnh, khả dụng 50, cần thu hồi 127. Nếu chính sách lấy 50 hiện có rồi ghi nợ điểm 77, kết quả là khả dụng 0, nghĩa vụ 77; không được vừa hiển thị -77 khả dụng vừa ghi thêm nợ 77 cho cùng khoản. Không tự trừ 1.270đ khỏi tiền hoàn nếu chương trình chưa quy định và khách chưa có căn cứ chấp thuận như vậy.

Nếu cùng hồ sơ còn hoàn 750 điểm đổi, cần thứ tự hoặc cách quyết toán rõ để hai tác động không bị bỏ sót. Có thể áp dụng khoản thu hồi lên số điểm được hoàn theo chính sách đã công bố; tổng ròng của hồ sơ vẫn phải giải thích được bằng +750 và −127, không chỉ một con số 623 không có nguồn. Không trộn số dư 50 của nhánh này vào bảng ca chính.

### 8.3. Người bán thiếu C-2 sau khi đã nhận đơn

Nhánh độc lập: K3 chưa giao, bên bán xác nhận không có C-2 và chấp nhận hủy phần này. Chưa tạo điểm tích giao hàng cho C-2 thì không có 127 khả dụng để thu hồi. Phải đóng quyền dự kiến của C-2 để một cập nhật giao cũ không tạo điểm sau đó.

Theo phương án bảo lưu quyền vì lỗi bên bán, giá các món còn lại, hỗ trợ phí giao và quà có thể được giữ như cam kết; đó phải là điều khoản riêng, không áp quy tắc mất quà vì trả tự nguyện. Hoàn 127.500đ và 750 điểm đổi cho C-2 đúng một lần. Nếu hàng chưa thu tiền, không ghi đã hoàn tiền; giảm nghĩa vụ thu hoặc hủy phần thu tương ứng theo thực tế.

### 8.4. COD thu theo nhiều đợt

Không áp số thu đủ 1.115.000đ của ca chính cho nhánh COD. Khi mỗi kiện thu một phần, phải phân bổ nghĩa vụ thu theo kiện nhưng giữ nguồn tiền từng đơn vị. Một món có quyền tiền hàng 127.500đ không có nghĩa cửa hàng đã thực thu đủ để hoàn 127.500đ ngay.

Ví dụ độc lập: riêng C-1 được hủy trước giao và chưa thu phần tiền này, thì giảm khoản còn phải thu, hoàn 750 điểm đổi và đóng quyền tích dự kiến; không ghi một giao dịch trả tiền mặt 127.500đ chưa từng nhận. Nếu tiền thu K1 đang được đối soát và chưa rõ khách đã trả bao nhiêu, ghi trạng thái chờ xác minh nguồn thu, không tự lấy trạng thái “đã giao” làm bằng chứng đã thu đủ.

### 8.5. Khách đổi quà nhưng món thay thế cũng là món cuối

Thay quà cần chấp thuận, giữ được quà thay và liên kết cùng QG-410. Hai khách cùng chọn món cuối không thể cùng có nghĩa vụ quà đã xác nhận nếu chính sách đòi giữ đủ hàng. Nếu đổi thất bại, giữ nguyên trạng thái quyền và phương án chưa giải quyết; không tự đánh dấu khách đã nhận quà khác.

Sau này trả hàng làm mất điều kiện, nghĩa vụ nhận lại phải trỏ tới hiện vật thực giao, không đòi khách trả G-1 ban đầu mà họ chưa từng nhận. Thay quà không làm tăng số suất và không tạo điểm tích nếu vẫn là quà giá 0đ.

## 9. Gửi lại, đồng thời và kết quả đến muộn

### 9.1. Một sự kiện gửi lại không phải một quyền mới

Cần phân biệt mã thông báo vận chuyển với sự kiện nghiệp vụ. Đơn vị A-1 giao thành công một lần có thể được báo bởi nhiều thông báo khác mã. Chống lặp chỉ theo mã thông báo là chưa đủ nếu các thông báo cùng nói về một kết quả giao của cùng đơn vị.

Các bất biến phải nghiệm thu được:

- Tổng điểm tích được cấp hợp lệ cho A-1 không vượt 255 theo bản gốc, trước các điều chỉnh hợp lệ khác đã được định nghĩa.
- Tổng điểm đổi hoàn cho A-1 không vượt 1.500 từ TD-410.
- Gửi lại cùng ý định I-410 không tạo thêm TD-410 hoặc một quyền giao hàng khác.
- Hai nhân viên mở hai hồ sơ cho cùng A-1 không thể cùng nhận đủ quyền hoàn 255.000đ và 1.500 điểm.
- Khi hoàn tiền đang chờ kết quả, phần đã duyệt và đang thực hiện phải chiếm hạn mức của đúng đơn vị; không cho hồ sơ khác hoàn lại toàn bộ chỉ vì cột “đã hoàn thành công” còn 0.

Không yêu cầu mọi tác động tiền, điểm và kho cùng kết thúc trong một thời điểm. Yêu cầu là mỗi tác động có chủ sở hữu, trạng thái và số còn phải hoàn thành; khi lỗi giữa chừng, chạy tiếp phải hoàn thiện phần thiếu thay vì lặp lại phần đã xong.

### 9.2. Hai hồ sơ khác nhau xử lý đồng thời

R-C1 và R-A1 cùng mở gần nhau cần xét **trạng thái cộng gộp của hàng giữ**, không mỗi hồ sơ đều nhìn đơn ban đầu 1.170.000đ rồi kết luận vẫn đủ quà. Kết quả sau cả hai được chấp nhận phải là nền 765.000đ và đúng một nghĩa vụ giải quyết QG-410.

Nếu báo giá cho khách được lập khi C-1 chưa trả, nhưng trước khi khách đồng ý A-1 thì C-1 đã chấp nhận trả, cần kiểm tra lại bản tình huống. Một phương án A-1 “khách giữ quà” đã hết căn cứ không được âm thầm xác nhận. Cần phản hồi phương án cập nhật và xin chấp thuận lại nếu nghĩa vụ khách thay đổi.

### 9.3. Chuyển điểm và chấp nhận trả cùng lúc

Với C-1, hai kết quả hợp lệ tùy thứ tự chốt:

1. Trả được chấp nhận trước khi chuyển: hủy 127 chờ, không tạo khả dụng.
2. Chuyển đã hoàn thành trước khi trả được chấp nhận: ghi cấp 127 rồi thu hồi 127.

Cả hai cho cùng điểm tích ròng 0 của C-1. Không được chọn kết hợp “đã chuyển 127” và “chỉ hủy chờ 127” khiến khách giữ lại 127; cũng không vừa hủy chờ vừa thu hồi khả dụng nếu chưa từng cấp.

Nếu một hồ sơ đã được tạm treo quyền chuyển, tác vụ đủ hạn phải nhìn thấy điều đó. Đến muộn không được viết lại quyết định đã hiệu lực chỉ dựa trên dấu thời gian hiển thị mà không xét nguồn và thứ tự nghiệp vụ đã ghi nhận.

### 9.4. Tiền đến sau khi giữ hàng và giữ điểm đã hết hạn

Nhánh này độc lập với đơn đã thu đủ của ca chính. Nếu I-410 hết hạn trước chấp nhận, giữ điểm và hàng đã giải phóng; B cuối được người khác mua, một khoản thanh toán đến muộn không tự hồi sinh đơn với giá cũ. Phải xử lý khoản tiền thực nhận qua nghĩa vụ trả lại hoặc phương án mua mới có chấp thuận, không chiếm lại B của người khác.

Không trừ lại 6.500 điểm chỉ vì nhận thông báo thanh toán. Nếu chưa có đơn hợp lệ dùng điểm, số điểm không được coi là tiêu dùng. Nếu một phần nghiệp vụ trước đó đã hoàn thành và đang phục hồi, báo rõ phần nào đã chốt, không tạo cả “đơn mới” và “khôi phục đơn cũ” cho cùng ý định.

### 9.5. Sơ đồ theo dõi một đơn vị hàng mua

```mermaid
flowchart TD
    A["Đơn vị đã được chấp nhận"] --> B["Lưu tiền và điểm phân bổ gốc"]
    B --> C{"Đã giao thành công?"}
    C -->|"Chưa"| D["Chưa phát sinh điểm tích chờ"]
    C -->|"Rồi"| E["Tạo một quyền điểm chờ theo đơn vị"]
    E --> F{"Có hồ sơ cản trở chuyển?"}
    F -->|"Có"| G["Treo quyền của đúng đơn vị"]
    F -->|"Không"| H{"Đủ bảy ngày?"}
    H -->|"Chưa"| P["Giữ nguyên quyền chờ và mốc gốc"]
    P --> F
    H -->|"Đủ"| I["Chuyển khả dụng đúng một lần"]
    G --> J{"Kết quả xét trả?"}
    J -->|"Bác"| H
    J -->|"Chấp nhận"| K["Hủy điểm chờ; hoàn điểm đổi theo gốc"]
    I --> L{"Trả sau khi đã cấp?"}
    L -->|"Có"| M["Thu hồi điểm đã cấp; hoàn điểm đổi"]
    L -->|"Không"| N["Giữ quyền tích theo lịch sử"]
    K --> O["Đối soát tiền, hàng và quyền quà ở cấp đơn"]
    M --> O
```

Đường “hoàn điểm đổi” không thể hiện rằng đã hoàn tiền thành công. Tiền có nghĩa vụ và trạng thái riêng; sơ đồ này chỉ giúp không lẫn điểm đang chờ với điểm đã cấp. Tương tự, kiểm tra quyền quà ở cấp đơn không có nghĩa cấp quà thêm một lần cho mỗi đường đi qua sơ đồ.

## 10. Dữ liệu cần giữ và đầu ra để người dùng tự đối chiếu

### 10.1. Sổ theo đơn vị

| Nhóm dữ liệu | Nội dung tối thiểu | Câu hỏi nó trả lời |
|---|---|---|
| Liên kết | Khách, đơn, dòng, đơn vị, ý định chấp nhận | Đây là món nào trong hai A? Có phải gửi lại không? |
| Giá lịch sử | Giá gốc, M130, giá trị đổi, tiền thực trả | Hoàn dựa trên bao nhiêu tiền khách đã trả cho món này? |
| Điểm đổi | Lần trừ TD-410, số phân bổ, lô/hạn, các lần hoàn | Còn được hoàn bao nhiêu điểm gốc? |
| Điểm tích | Nền tính, quy tắc phần nguyên, điểm tối đa | Vì sao C-1 được 127 chứ không phải 128? |
| Giao hàng | Kiện thực giao, số lượng, thời điểm, bằng chứng hợp lệ | Mốc bảy ngày bắt đầu từ đâu? |
| Chuyển điểm | Ngày xét, tạm treo, đã chuyển, căn cứ quyết định | Đã khả dụng hay còn chờ? |
| Trả và đảo | Hồ sơ, đơn vị chấp nhận, hủy chờ hoặc thu hồi, số lũy kế | Có đảo hai lần không? |
| Tiền hoàn | Được duyệt, đang thực hiện, thành công, thất bại xác định | Số nào còn phải trả mà không được tạo yêu cầu trùng? |

Không cần cung cấp cho kho toàn bộ số dư điểm của khách hoặc lịch sử tài khoản không liên quan. Kho cần biết hiện vật, số lượng, liên kết hồ sơ và yêu cầu nhận lại G; bộ phận quyền lợi cần biết quyết định trả hợp lệ, không phải tất cả thông tin thanh toán nhạy cảm.

### 10.2. Sổ quyền cấp đơn

QG-410 giữ số suất 1, nền xét ban đầu, phiên bản chính sách, tình trạng giữ/giao G thực tế và nghĩa vụ nhận lại. Lượt hỗ trợ giao giữ kỳ tháng 04, căn cứ Vàng tại chấp nhận, mức 40.000đ và điều kiện khôi phục nếu có. Không gộp hai quyền này chỉ vì cùng xuất hiện ở khối “ưu đãi”.

Giao diện khách nên giải thích được: “Bạn đã dùng 6.500 điểm; đã được trả lại 2.250 điểm vì trả A-1 và C-1; điểm tích còn hưởng 722; phí giao đã thanh toán 10.000đ không hoàn theo phương án đã chọn.” Khi đang chờ chuyển, hiển thị ngày theo từng nhóm đơn vị, không hứa tất cả điểm sẽ về cùng ngày.

Vận hành cần một bảng đối chiếu theo đơn thay vì phải cộng bằng tay từ tin vận chuyển. Bảng phải tách tổng đủ điều kiện, chờ, đã khả dụng, đã thu hồi, giữ để tiêu và nghĩa vụ điểm cần bù nếu có. Một cột “tổng điểm” duy nhất che mất phần khách được dùng thực sự.

## 11. Ma trận nghiệm thu của tình huống

Các ca dưới đây nêu kết quả quan sát được. Ca N01–N12 đi theo lịch chính khi thích hợp; ca tranh chấp, lỗi hoặc nhánh thay thế phải khởi tạo dữ kiện độc lập như mô tả, không cộng dồn vào cùng lịch sử.

| Mã | Tình huống | Kết quả bắt buộc |
|---|---|---|
| N01 | Chấp nhận I-410 với đủ hàng, quà, lượt và 20.000 điểm | Một O-410, một TD-410 trừ 6.500; khả dụng 13.500; một QG và một lượt giao |
| N02 | Khách gửi lại I-410 hai lần sau mất phản hồi | Cùng kết quả O-410; không trừ thêm điểm, giữ thêm B hoặc thêm suất |
| N03 | K1 giao thành công một lần, hai thông báo khác mã | Chỉ 382 chờ của A-1/C-1, mốc 10/04 10:00 |
| N04 | K2 giao khi hạng hiện tại đã là Bạc | Thêm 340 chờ; giao G theo cam kết; không truy thu 40.000đ |
| N05 | K3 giao đủ, chưa đơn vị nào đủ bảy ngày ngoài lịch đã nêu | Tổng chờ tối đa 1.104; không làm tất cả khả dụng vì đơn đóng |
| N06 | Tác vụ xét K1 chạy đúng mốc và chạy lại | Chỉ chuyển 382, khả dụng 13.882; chờ còn 722 |
| N07 | R-C1 được chấp nhận ngày 11/04 | Hoàn 750 điểm, thu hồi 127; khả dụng 14.505; quà còn đủ ngưỡng |
| N08 | R-A1 được chấp nhận trước mốc của B-1 | Hoàn 1.500 điểm, thu hồi 255; khả dụng 15.750; không đụng điểm B-1 |
| N09 | A-1 trả làm nền quà còn 765.000đ; G đã giao | Mở đúng một nghĩa vụ giải quyết QG; không chỉ xóa dòng G |
| N10 | G-1 được nhận lại cùng R-A1 và xác nhận hai lần | Một lần nhận G-1, không phát sinh tiền hoàn quà, không sinh quyền quà mới |
| N11 | Đủ hạn B-1 rồi A-2/C-2 | Cuối ca khả dụng 16.472, chờ 0, giữ 0; tích ròng 722 |
| N12 | Đối chiếu sau hai khoản hoàn thành công | Hoàn 382.500đ; ròng 732.500đ, gồm 10.000đ phí giao |
| N13 | C-1 chấp nhận trả trước đủ hạn trong nhánh riêng | Hủy 127 chờ, không thu hồi 127 chưa cấp; hoàn điểm đổi đúng một lần |
| N14 | Hồ sơ C-1 đang xét, A-1 không bị vướng | Treo chuyển C-1 nếu chính sách yêu cầu; A-1 vẫn chuyển đúng hạn |
| N15 | Hồ sơ treo C-1 bị bác sau ngày đủ bảy ngày | Xét theo mốc giao gốc và căn cứ hiện tại; không đặt lại bảy ngày từ lúc bác |
| N16 | Chuyển điểm và chấp nhận trả C-1 xảy ra đồng thời | Tích ròng C-1 bằng 0; chỉ hủy chờ hoặc cấp rồi thu hồi, không kết hợp sai |
| N17 | Hai nhân viên mở hồ sơ cho cùng A-1 | Tổng quyền hoàn không vượt 255.000đ, 1.500 điểm và một lần đảo 255 |
| N18 | Hoàn tiền A-1 đang chờ, khách gửi lại | Giữ nguyên nghĩa vụ đang chờ, không tạo thêm khoản đủ 255.000đ |
| N19 | R-C1 và R-A1 được xử lý gần nhau | Nền cộng gộp còn 765.000đ; giải quyết QG đúng một suất |
| N20 | Thiếu điểm để thu hồi ở nhánh có tiêu dùng sau | Ghi đúng khả dụng/nghĩa vụ theo chính sách; không báo đã thu đủ khi chưa đủ |
| N21 | C-2 bị hủy do người bán trước giao ở nhánh riêng | Không cấp điểm cho C-2; hoàn đúng tiền/điểm đã dùng, bảo lưu quyền theo điều khoản lỗi bên bán |
| N22 | Kho mới nhận hàng trả nhưng chưa kiểm nhận | Không coi hàng lập tức bán được, không coi mọi hồ sơ tiền/điểm đã xong |
| N23 | Giữ đã hết hạn, B cuối thuộc đơn khác, tiền đến muộn | Không tự hồi sinh cam kết hay trừ điểm; xử lý tiền thực nhận bằng nghĩa vụ riêng |
| N24 | Khách xem sao kê sau toàn bộ ca chính | Nhìn được từng nguồn +2.250 và −382, không chỉ một điều chỉnh ròng thiếu căn cứ |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả trong bài | Cách sửa yêu cầu |
|---|---|---|
| Cộng 1.104 điểm khi K1 giao | Tặng điểm cho B-1/A-2/C-2 chưa nhận | Lịch tích gắn đúng đơn vị thực giao |
| Chờ K3 giao rồi đặt lại lịch cho tất cả | Khách nhận K1 bị chậm quyền không có căn cứ | Mỗi đơn vị giữ mốc giao riêng |
| Trừ 6.500 điểm mỗi kiện | Khách bị trừ nhiều hơn giao dịch đã đồng ý | Một lần tiêu theo ý định chấp nhận, kiện chỉ tham chiếu phân bổ |
| Dùng 1.170.000đ làm nền tích | Tích cả giá trị đã giảm bằng điểm, trái chính sách | Dùng tiền hàng sau cả hai lớp giảm |
| Lấy 1.105 điểm rồi thu hồi theo đơn vị | Tổng cấp và tổng đảo không cùng quy tắc | Chốt đơn vị làm tròn và lưu kết quả ổn định |
| Thu hồi C-1 khỏi cả chờ và khả dụng | Khách mất 127 điểm hai lần | Theo trạng thái hiệu lực: hủy chờ hoặc thu hồi đã cấp |
| Trả A-1 rồi xóa điểm cả dòng A | A-2 đang giữ cũng mất 255 điểm | Theo dõi số lượng và đơn vị trong dòng |
| Gộp hoàn điểm đổi và tích thành một mục “hoàn điểm” | Không biết 750 là trả quyền gốc, 127 là thu hồi | Giữ hai nghiệp vụ, hai liên kết nguồn dù hiển thị thêm số ròng |
| Trả tiền mặt thay cho 750 điểm | Hoàn 7.500đ tiền khách chưa trả | Khôi phục điểm theo nguồn; tiền hoàn chỉ 127.500đ |
| Cấp ba suất G vì ba kiện | Vượt một quyền QG-410 đã cam kết | Quyền cấp đơn, hiện vật thực hiện liên kết về cùng suất |
| Xét hạng Bạc khi K2 giao | Thu thêm phí trái bản khách chấp nhận | Giữ căn cứ Vàng và phiên bản điều khoản lúc chấp nhận |
| Mỗi hồ sơ trả xét ngưỡng trên đơn gốc | Cả hai đều kết luận khách giữ quà dù tổng còn 765.000đ | Xét trạng thái cộng gộp và phát hiện phương án lỗi thời |
| Hoàn lại lượt phí giao khi bất kỳ món nào trả | Khách dùng lại quyền dù vẫn giữ phần đơn đã được giao | Chốt điều kiện khôi phục riêng, không suy từ trạng thái hoàn tiền |
| Lấy “đã hoàn thành công = 0” làm hạn mức còn nguyên | Gửi thêm khoản hoàn khi lệnh đầu đang chờ | Tính cả phần được duyệt/đang thực hiện có hiệu lực |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập. Không cộng số dư hoặc sự kiện của bài này sang bài khác. Hãy lập bảng theo đơn vị trước, sau đó cộng lên sổ điểm, tiền và quyền cấp đơn.

### Bài 1. Đọc lịch giao thay vì nhìn trạng thái toàn đơn

Dùng nguyên dữ kiện O-410, nhưng **không có trả hàng**, không có lần dùng điểm mới và không đổi lịch giao.

1. Lập số khả dụng và số chờ ngay sau K2 giao, trước K3.
2. Ngay sau mốc 10/04 10:00, toàn đơn đã giao đủ nhưng chỉ K1 đủ bảy ngày. Hai số là bao nhiêu?
3. Nếu thông báo K2 đến lại sau 12/04 12:00 thì có được cộng thêm 340 không?
4. Cuối 16/04, khách có bao nhiêu khả dụng? Có dùng thêm lượt hỗ trợ giao nào cho K3 không?

<details>
<summary>Phần tự đối chiếu bài 1</summary>

1. Sau K2: khả dụng 13.500, chờ 382 + 340 = 722. K3 chưa giao nên chưa tạo 382 chờ của K3.
2. Sau 10/04 10:00: K3 đã giao ngày 09/04, trước xét tổng chờ là 1.104; chuyển K1 382 làm khả dụng 13.882, chờ 722. Đã giao đủ không làm hai mốc còn lại hết hạn sớm.
3. Không. Đến 12/04 12:00, B-1 chuyển 340 một lần, khả dụng 14.222, chờ 382. Một thông báo giao lại của B-1 không tạo quyền chờ hoặc lần chuyển mới.
4. Cuối 16/04, khả dụng 20.000 − 6.500 + 1.104 = 14.604, chờ 0, giữ 0. Lượt hỗ trợ giao của O-410 vẫn là một; K3 không tiêu thêm lượt. Số thấp hơn ca có trả một phần không có nghĩa có lỗi: trong ca trả, khách được khôi phục điểm đổi cho hàng đã trả, trong khi mất điểm tích tương ứng.

</details>

### Bài 2. Một phần trả trước hạn, phần kia giữ lại

Ca riêng dùng O-410, không có hai lần trả của lịch chính. Ngày 08/04, C-1 được chấp nhận trả và hoàn tiền thành công. Không trả món nào khác, không dùng điểm thêm; lịch giao các món còn lại giữ nguyên.

1. Hãy nêu ba tác động tiền, điểm đổi và điểm tích của C-1.
2. Ngay trước và sau 10/04 10:00, khả dụng/chờ là bao nhiêu? Lưu ý K3 đã giao ngày 09/04.
3. Quà có còn điều kiện không? Có được hoàn thêm giá G không?
4. Cuối 16/04, đối chiếu khả dụng, điểm tích ròng và tiền ròng cửa hàng giữ.

<details>
<summary>Phần tự đối chiếu bài 2</summary>

1. Hoàn tiền 127.500đ; hoàn 750 điểm đổi; hủy 127 điểm chờ của C-1. Không thu hồi 127 từ khả dụng vì chưa từng chuyển. Ngay sau trả khả dụng 14.250.
2. Trước 10/04 10:00, ba kiện đã giao nhưng C-1 bị loại: chờ A-1 255 + B-1 340 + A-2 255 + C-2 127 = 977, khả dụng 14.250. Sau chuyển A-1 255: khả dụng 14.505, chờ 722. Không chuyển 382 vì C-1 đã trả.
3. Nền xét còn 1.035.000đ nên giữ quyền quà. Không có tiền hoàn G giá 0đ. Hỗ trợ giao và phí khách trả không đổi theo điều khoản đã nêu.
4. Tích ròng cuối là 977; khả dụng 20.000 − 6.500 + 750 + 977 = 15.227. Tiền ròng 1.115.000 − 127.500 = 987.500đ, gồm phí giao 10.000đ. Điểm chờ và giữ bằng 0. Lịch đã hủy 127 không được tái tạo bởi thông báo K1 đến lại.

</details>

### Bài 3. Tự dựng sổ cho giỏ mới, giao hai đợt và trả một món

Ca độc lập O-620, không dùng số dư của O-410. Khách có 10.000 điểm khả dụng, không bị giữ; một điểm đổi thành 10đ giảm hàng. Đơn có X một chiếc giá 600.000đ và Y hai chiếc, mỗi chiếc 200.000đ. Mã giảm 100.000đ phân bổ theo giá gốc; khách đổi 4.500 điểm, thành 45.000đ giảm theo tỷ trọng tiền sau mã. Phí giao khách trả 20.000đ, không có hỗ trợ hay quà. Cửa hàng thu đủ trước giao.

Quy tắc tích giống O-410: phần nguyên tiền hàng sau cả hai lớp giảm chia 1.000đ cho từng đơn vị; chờ đủ bảy ngày sau giao. Đợt T1 giao X-1 và Y-1, đợt T2 giao Y-2. T2 giao sau T1 và trước khi T1 đủ bảy ngày. Y-1 được chấp nhận trả sau khi T1 đã chuyển điểm khả dụng, trước lúc T2 đủ hạn. Điểm đổi gốc còn hiệu lực; không có lần dùng điểm khác; phí giao không hoàn. Tiền hoàn và các điều chỉnh điểm của Y-1 hoàn thành đúng một lần.

1. Phân bổ mã và điểm đổi xuống X-1, Y-1, Y-2; tính tiền thực trả và điểm tích của từng món.
2. Lập số khả dụng/chờ sau T1 giao, sau T2 giao, sau T1 đủ hạn.
3. Tính tiền và điểm khi trả Y-1; món Y-2 có bị mất điểm không?
4. Khi T2 đủ hạn, đối chiếu khả dụng cuối và tiền ròng còn giữ.
5. Nêu kết quả nếu cùng yêu cầu trả Y-1 được gửi lại trong lúc khoản tiền hoàn đang chờ.

<details>
<summary>Phần tự đối chiếu bài 3</summary>

1. Mã phân bổ X-1: 60.000đ; Y-1 và Y-2 mỗi món 20.000đ. Sau mã tương ứng 540.000/180.000/180.000đ. Điểm đổi phân bổ X-1 2.700 điểm = 27.000đ; mỗi Y 900 điểm = 9.000đ. Tiền hàng thực trả X-1 513.000đ, mỗi Y 171.000đ; tổng 855.000đ. Cộng phí giao 20.000đ, thực thu 875.000đ. Điểm tích tối đa 513 + 171 + 171 = 855.

2. Sau chấp nhận, khả dụng 10.000 − 4.500 = 5.500. Sau T1 giao: chờ 684, khả dụng 5.500. Sau T2 giao trước các mốc đủ hạn: chờ 855, khả dụng 5.500. Khi T1 đủ hạn: chuyển 684, khả dụng 6.184, chờ 171 của Y-2.

3. Trả Y-1: hoàn tiền 171.000đ, hoàn 900 điểm đổi, thu hồi 171 điểm tích đã cấp. Khả dụng thành 6.184 + 900 − 171 = 6.913; chờ của Y-2 vẫn 171. Y-2 không bị mất 171 điểm chỉ vì cùng sản phẩm với Y-1.

4. Khi Y-2 đủ hạn, khả dụng cuối 7.084, chờ 0; đối chiếu 10.000 − 4.500 + 900 + 513 + 171 = 7.084. Tiền ròng 875.000 − 171.000 = 704.000đ, gồm X-1 513.000đ + Y-2 171.000đ + phí 20.000đ. Không trả tiền mặt 9.000đ của điểm đổi.

5. Khi gửi lại hồ sơ, trả cùng nghĩa vụ hoàn đang chờ; không tạo thêm 171.000đ hay thêm 900 điểm. Nếu điểm đã hoàn mà tiền chưa xong, tiếp tục phần tiền còn thiếu, không lặp cả bộ điều chỉnh.

</details>

### Bài 4. Thiết kế sổ giao ba đợt khi trả trước hạn và tiền hoàn còn chờ

Ca độc lập O-830. Khách có 12.000 điểm khả dụng còn hiệu lực, không giữ/chờ hay giao dịch điểm khác. Một điểm đổi giảm 10đ tiền hàng. Giỏ gồm D-1, D-2 mỗi món 250.000đ và E-1 giá 500.000đ; mã M100 giảm 100.000đ theo tỷ trọng giá gốc; khách đổi 4.500 điểm, giảm 45.000đ phân bổ theo tiền sau mã. Điểm tích là phần nguyên tiền hàng sau hai lớp giảm chia 1.000đ cho mỗi đơn vị, chuyển khả dụng đúng bảy ngày sau giao nếu không bị cản trở. Thu đủ tiền trước giao.

Phí giao 30.000đ được hỗ trợ 20.000đ bằng một lượt đã chốt, khách trả 10.000đ. Một quà H giá 0đ theo đơn nếu tiền hàng sau mã, trước điểm đổi từ 800.000đ. Khi trả tự nguyện làm mất ngưỡng, chính sách yêu cầu phương án quà có chấp thuận; ca này khách trả H và đã kiểm nhận, không trừ giá quà. Phí khách chịu không hoàn, hỗ trợ và lượt không truy thu/khôi phục vì đơn vẫn có hàng giữ.

Lịch UTC+7: D-1 giao 02/05/2027 09:00; E-1 và H giao 04/05 12:00; D-2 giao 06/05 15:00. Ngày 10/05, E-1 và H được chấp nhận trả trước khi E-1 đủ hạn; các điều chỉnh điểm đã ghi đúng một lần, tiền hoàn đang chờ ngân hàng. Không trả D. Hai nhân viên cùng mở hồ sơ cho E-1, sau đó thông báo giao E-1 cũ đến lại; ngân hàng cuối cùng xác nhận thành công hai lần cho cùng lệnh hoàn.

1. Lập bảng ba đơn vị: mã phân bổ, điểm đổi, tiền thực trả, điểm tích tối đa; tính số tiền thực thu.
2. Lập sổ khả dụng/chờ sau ba đợt giao, sau 09/05 09:00, sau chấp nhận trả E-1 và sau D-2 đủ hạn.
3. Mô tả số tiền và điểm ở lúc hoàn đang chờ; quy tắc chống hai hồ sơ và hai kết quả tiền, kể cả phần điểm đã ghi.
4. Đối soát tiền ròng, hàng giữ, quyền H và lượt hỗ trợ cuối ca.
5. Viết ít nhất sáu tiêu chí Given–When–Then phủ lịch riêng, trả trước hạn, yêu cầu trùng và một nhánh E-1 được chấp nhận trả đúng lúc đủ hạn thay cho 10/05.

<details>
<summary>Phần tự đối chiếu bài 4</summary>

1. M100 phân bổ D-1/D-2/E-1 là 25.000/25.000/50.000đ. Tiền sau mã 225.000/225.000/450.000đ; điểm đổi 1.125/1.125/2.250, tương ứng 11.250/11.250/22.500đ. Tiền thực trả 213.750/213.750/427.500đ; tích 213/213/427, tổng 853 điểm chứ không phải phần nguyên của tổng tiền 855.000đ. Thực thu là 855.000 + 10.000 = 865.000đ.
2. Sau chấp nhận còn 7.500 khả dụng. Sau D-1 giao: chờ 213; sau E-1 giao: chờ 640; sau D-2 giao: chờ 853, khả dụng vẫn 7.500. Ngày 09/05 09:00 chuyển D-1 213: khả dụng 7.713, chờ 640. Ngày 10/05 hủy E-1 427 chờ, hoàn 2.250 điểm đổi: khả dụng 9.963, chờ D-2 213. Ngày 13/05 15:00 chuyển D-2 213: khả dụng 10.176, chờ/giữ 0. Đối chiếu 12.000 − 4.500 + 2.250 + 213 + 213 = 10.176.
3. Nghĩa vụ tiền của E-1 là 427.500đ, đang thực hiện nên vẫn chiếm hạn mức dù thành công còn 0. Khôi phục +2.250 điểm và hủy 427 chờ đã ghi không được làm lại trong hồ sơ thứ hai. Phản hồi hồ sơ hiện có hoặc từ chối phần trùng theo đơn vị; ghi một kết quả hoàn thành công khi nhận xác nhận hợp lệ. Không tạo 427 điểm chờ lại từ thông báo giao cũ.
4. Khách giữ D-1/D-2; tiền hàng 427.500đ, cộng 10.000đ phí thành 437.500đ ròng; đối chiếu 865.000 − 427.500. Nền quà còn 450.000đ, dưới 800.000đ; H đã trả và kiểm nhận, nghĩa vụ nhận lại đóng một lần, không hoàn tiền H. Lượt hỗ trợ vẫn một lượt đã dùng, không nhân ba theo kiện.
5. Có thể dùng sáu tiêu chí sau; mỗi hàng là một phép kiểm với đầu vào riêng khi cần:

| Ca | Given | When | Then |
|---|---|---|---|
| BT4-1 | Chỉ D-1 đã giao | Tác vụ xét chạy trước 09/05 09:00 | Chỉ 213 chờ, không cấp E-1/D-2 hay chuyển trước hạn |
| BT4-2 | Ba kiện đã giao và D-1 không bị treo | Đúng 09/05 09:00 | Khả dụng 7.713, chờ 640, chạy lại không đổi |
| BT4-3 | E-1 còn 427 chờ ngày 10/05 | Chấp nhận trả E-1/H | +2.250 điểm đổi, hủy 427 chờ; không thu hồi điểm chưa cấp; nghĩa vụ tiền 427.500đ |
| BT4-4 | Điểm đã điều chỉnh, tiền còn chờ | Nhân viên thứ hai yêu cầu hoàn E-1 | Không cấp thêm +2.250 và không tạo khoản 427.500đ mới |
| BT4-5 | E-1 đã trả, một lệnh hoàn có hiệu lực | Tin giao cũ và kết quả tiền thành công đến lại | Không tái tạo 427 chờ; tổng hoàn thành công chỉ 427.500đ |
| BT4-6 | Nhánh độc lập: E-1 chưa trả ngày 10/05, đến 11/05 12:00 đồng thời đủ hạn và chấp nhận trả | Phân xử chuyển điểm với trả | Trả trước thì hủy 427 chờ; chuyển trước thì +427 rồi −427; tích ròng E-1 luôn 0, chỉ hoàn 2.250 điểm đổi một lần |

Nhánh BT4-6 thay mốc trả của ca chính, không cộng thêm lần hoàn. Nếu hồ sơ đã được treo xét trước mốc thì không được chuyển trong lúc treo. Kết quả sau khi xử lý hết phần hợp lệ vẫn khớp hạn mức của E-1 và không làm D-2 mất lịch.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ba lần giao không đồng nghĩa ba lần tiêu điểm đổi hoặc ba quyền quà?
2. “Đã chuyển khả dụng lũy kế” khác số điểm tích ròng còn hưởng sau trả ở điểm nào?
3. Khi hồ sơ trả chỉ đang xét, vì sao không vừa xóa điểm gốc vừa đặt lịch bảy ngày mới nếu hồ sơ bị bác?
4. Tại sao điểm đổi phải có nguồn lô/hạn và lần trừ gốc khi hoàn lại, dù số tiền hoàn đã tính được?
5. Khoản tiền hoàn chưa có kết quả có thể được bỏ qua khi tính hạn mức còn hoàn không? Nếu điểm đã đảo thì sao?
6. Hạng hiện tại đã giảm và một kiện giao sau cùng bị chậm có tự làm thay đổi hỗ trợ giao đã cam kết hoặc lịch điểm của kiện đầu không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Quyền tiêu và quà gắn lần chấp nhận của đơn; kiện chỉ là cách thực hiện lượng hàng. Mỗi kiện tham chiếu phần phân bổ của nó, không tạo thêm TD-410, QG-410 hay lượt tháng.
2. Lũy kế ghi những lần đã chuyển, không xóa lịch sử sau thu hồi. O-410 từng chuyển 1.104, đã thu hồi 382 nên tích ròng còn 722; số khả dụng tài khoản còn gồm điểm gốc và điểm đổi được khôi phục.
3. Đang xét chưa phải chấp nhận trả. Chính sách có thể treo chuyển đúng đơn vị, nhưng khi bác phải xét theo ngày giao gốc; đặt lại lịch sẽ tước thời gian khách đã chờ, còn xóa gốc làm mất dấu quyết định.
4. Hoàn điểm là đảo một quyền đã tiêu, không tặng điểm mới vô thời hạn hoặc hoàn tiền mặt thay thế. Nguồn lô/hạn cho biết điểm trả lại có dùng được hay phải xử lý theo chính sách hết hạn riêng.
5. Không. Phần đã duyệt/đang thực hiện vẫn chiếm hạn mức để không hoàn lặp trong lúc chưa rõ kết quả. Điểm đã đảo được giữ trạng thái hoàn thành riêng; tiếp tục tiền còn thiếu, không lặp toàn hồ sơ.
6. Không trong chính sách bài. Hỗ trợ dùng căn cứ Vàng tại chấp nhận; lịch tích bám ngày giao từng đơn vị. Chỉ thay đổi có căn cứ theo điều khoản riêng mới tác động, không suy từ hạng hay trạng thái tổng đơn hiện tại.

</details>

## Checklist nghiệm thu

- [ ] Kiểm đủ năm đơn vị mua và G-1; mỗi lần giao/trả truy được đúng lượng, không chỉ tên dòng hoặc mã kiện.
- [ ] Cộng phân bổ M130 ra 130.000đ, điểm đổi ra 6.500, tiền hàng ra 1.105.000đ và thực thu ra 1.115.000đ.
- [ ] Chạy phép phần nguyên theo từng đơn vị, đối chiếu tổng tích tối đa 1.104, không tự đổi sang 1.105 theo tổng đơn.
- [ ] Kiểm mỗi lịch đủ bảy ngày theo UTC+7 của chính lần giao, đúng mốc mới được xét chuyển và tác vụ lặp không cấp thêm.
- [ ] Mô phỏng hồ sơ treo/bác: chỉ treo đơn vị liên quan, khi bác không đặt lại lịch của các đơn vị khác hoặc của chính món.
- [ ] Chạy cả hai thứ tự chuyển điểm và chấp nhận trả; chỉ hủy chờ hoặc cấp rồi thu hồi, tích ròng món trả bằng 0.
- [ ] Đối chiếu mỗi lần hoàn điểm đổi với lần trừ gốc, đơn vị, lô/hạn; không hoàn thêm giá trị đổi bằng tiền mặt.
- [ ] Kiểm hai hồ sơ cùng món và khoản hoàn chờ vẫn chiếm hạn mức; chạy tiếp phần thiếu mà không đảo điểm đã xong lần nữa.
- [ ] Cộng hai lần trả O-410 ra +2.250 điểm đổi, −382 điểm tích, 382.500đ hoàn và 732.500đ tiền ròng.
- [ ] Xét QG-410 trên nền cộng gộp hàng giữ 765.000đ; nhận lại đúng G-1, một lần, không sinh khoản hoàn giá quà.
- [ ] Kiểm hạng Bạc và chia ba kiện không viết lại hỗ trợ 40.000đ, phí khách 10.000đ hay một lượt tháng đã chốt.
- [ ] Chạy nhánh tiền đến sau hết giữ với hàng cuối thuộc người khác; không hồi sinh cam kết và chỉ xử lý khoản thực nhận xác minh được.

## Kết luận thực hành

Qua các bài thực hành, một kết quả cuối khớp tổng chỉ là điểm bắt đầu. Bản phân tích đủ dùng phải giải thích được mỗi số thuộc món nào, quyền nào, mốc nào và đã từng bị tác động hay chưa. Đó là cách giữ trải nghiệm khách nhất quán khi một đơn đi qua nhiều đợt giao, nhiều lần xét điểm và nhiều hồ sơ trả khác nhau.

## Tài liệu tham khảo

1. [Square Developer — Manage Loyalty Points](https://developer.squareup.com/docs/loyalty-api/loyalty-points). Tra cứu sự kiện cộng/điều chỉnh điểm và liên kết với giao dịch để thiết kế sổ có nguồn, không chỉ số dư cuối.
2. [Square Developer — Manage Loyalty Rewards](https://developer.squareup.com/docs/loyalty-api/loyalty-rewards). Tra cứu khác biệt giữa điểm giữ cho quyền đổi, quyền đã dùng và giải phóng điểm; không đánh đồng xem ưu đãi với tiêu điểm.
3. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status). Tra cứu các trục đơn, thanh toán, thực hiện hàng và trả hàng để tránh coi một trạng thái tổng là bằng chứng mọi nghĩa vụ đã hoàn thành.

Các nguồn trên minh họa các mô hình vận hành thực tế, không quy định sẵn lịch bảy ngày, tỷ lệ đổi, ngưỡng quà hoặc cách làm tròn của O-410. Những con số và mốc trong bài là chính sách giả định đã chốt ở mục 2–3; triển khai trên một nền tảng cần đối chiếu khả năng hỗ trợ và điều khoản cụ thể.
