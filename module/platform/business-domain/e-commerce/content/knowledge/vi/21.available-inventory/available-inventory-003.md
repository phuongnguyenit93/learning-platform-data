# Phân tích tồn theo mã hàng, kho, lô và tình trạng chất lượng

> **Trọng tâm bài học:** Phân tích mỗi số tồn theo đúng biến thể, kho, lô và chất lượng, rồi xác định tập hàng có thể bảo đảm cho một lời hứa mua cụ thể. **Nguyên tắc cốt lõi:** Lọc điều kiện trước khi cộng, trừ mỗi quyền giữ và dự phòng đúng một lần; tiền hoàn, hàng về và quyết định được bán lại phải có bằng chứng riêng.

## Mục tiêu học tập

- Xác định hạt số dư và đơn vị đo đủ để phân biệt biến thể, kho, lô và tình trạng chất lượng.
- Tính khả dụng trên tập đủ điều kiện mà không cộng trùng cấp tổng, trừ trùng quyền giữ hoặc dự phòng.
- Đối chiếu tác động của giữ, xuất, nhận trả và chuyển chất lượng bằng số lượng cùng chứng từ nguồn.
- Thiết kế kết quả xử lý khi lô đã giữ bị cách ly, thiếu truy vết hoặc hai ý định tranh đơn vị hàng cuối.
- Viết tiêu chí nghiệm thu nối được dòng đơn, cấp phát hàng và khoản hoàn mà không dùng trạng thái của đối tượng này thay đối tượng khác.

## 1. Một con số tồn ở đầu sản phẩm chưa trả lời được có bán được hay không

Một mẫu áo có thể còn 18 chiếc trong hệ thống nhưng khách vẫn không mua được đúng biến thể, đúng nơi giao hoặc đúng chất lượng đã cam kết. Sáu chiếc có thể là cỡ L trong khi khách chọn cỡ M; một phần ở kho không phục vụ địa chỉ nhận; một phần đang giữ cho đơn khác; một phần đang chờ kiểm tra chất lượng. Cộng tất cả thành “còn 18” làm mất những điều kiện quyết định quyền nhận đơn.

Trong thương mại điện tử, phân tích tồn không dừng ở câu hỏi “còn bao nhiêu?”. Cần trả lời:

- Còn đúng **mã hàng có thể đặt mua** nào, với đơn vị đo nào?
- Số lượng nằm ở kho và vị trí nào, thuộc lô nào nếu có quản lý lô?
- Phần nào đáp ứng chất lượng và chính sách bán tại thời điểm quyết định?
- Phần nào đã được giữ hoặc cam kết cho đơn khác?
- Có thể phục vụ đơn mới từ đâu, theo điều kiện giao đã hứa, mà không sử dụng hai lần cùng một đơn vị hàng?

Bài này xây dựng cách phân tích dữ liệu và quy tắc nghiệp vụ theo bốn chiều chính: **mã hàng – kho – lô – tình trạng chất lượng**. Các con số, mã hàng và chính sách trong ví dụ đều là dữ kiện giả định để luyện phân tích, không phải quy định áp dụng cho mọi nhà bán. Không suy chính sách hoàn tiền, hạn dùng hoặc thời hạn giữ tồn từ tên trạng thái của một nền tảng.

## 2. Chốt hạt dữ liệu trước khi đặt công thức tồn khả dụng

### 2.1. Mã hàng bán được khác sản phẩm để trưng bày

Sản phẩm “Áo thun X” là đối tượng mô tả cho khách. Các biến thể `AO-X-XANH-M` và `AO-X-XANH-L` là hai mã hàng có thể được theo dõi riêng. Mua cỡ M không được lấy tồn cỡ L để xác nhận đủ hàng, trừ khi khách đã chấp thuận một giao dịch thay thế có quy tắc riêng.

Phải thống nhất mã nhận diện giữa giỏ hàng, dòng đơn, giữ tồn, công việc kho và hàng trả. Nếu trang bán dùng một mã, kho dùng mã khác, cần quan hệ ánh xạ có hiệu lực và bằng chứng biến thể khách đã xác nhận. Không dùng tên hiển thị làm khóa nối vì tên có thể đổi, trùng hoặc được dịch.

Đơn vị đo cũng thuộc nghĩa của số lượng. Một hộp sáu sản phẩm không bằng một sản phẩm lẻ. Nếu có chuyển đổi hộp–chiếc, phải chốt hệ số, quy tắc được phép tách hộp và thời điểm ghi nhận việc chuyển đổi. Không cộng `3 hộp + 4 chiếc = 7` rồi dùng số đó để nhận đơn.

### 2.2. Kho khác vị trí và khác phạm vi phục vụ

**Kho** là địa điểm hoặc đơn vị quản lý hàng được nhận diện trong nghiệp vụ. **Vị trí** là ngăn, kệ hoặc vùng bên trong kho. Địa điểm có hàng không mặc nhiên được dùng để thực hiện mọi đơn thương mại điện tử.

Ví dụ, kho cửa hàng có hai chiếc nhưng đang ngừng nhận công việc giao trực tuyến trong ngày. Hai chiếc vẫn là hàng vật lý; quyền dùng chúng cho một lời hứa giao mới có thể bằng không. Cần tách:

| Câu hỏi | Dữ liệu và quy tắc cần có |
| :--- | :--- |
| Hàng nằm ở đâu? | Kho, vị trí, chủ thể quản lý và bằng chứng nhập/xuất |
| Kho nào được phục vụ kênh này? | Quan hệ kho–kênh, thời điểm hiệu lực, loại dịch vụ |
| Có giao được tới khách không? | Phạm vi địa chỉ, điều kiện giao, lịch năng lực theo chính sách |
| Có được chia đơn không? | Chính sách tách giao, điều kiện chấp nhận và phí khách phải trả |
| Hàng ở kho khác có về kịp không? | Quy tắc điều chuyển, bằng chứng và cam kết tương ứng, không chỉ khoảng cách |

Tồn toàn mạng và tồn dùng cho một đơn là hai phép tổng hợp khác nhau. Không dùng tổng toàn mạng để hứa giao một kiện từ một kho nếu không có kho nào đáp ứng đủ.

### 2.3. Lô là chiều truy vết, không phải một loại chất lượng

Một lô có thể nhận diện đợt sản xuất, lần nhận hoặc một nhóm hàng cần truy vết theo chính sách. Quan hệ lô với mã hàng phải rõ: cùng chuỗi mã lô do hai nhà cung cấp sử dụng không đủ chứng minh là cùng một lô nghiệp vụ.

Một lô có thể chứa hàng tốt, hàng đang chờ kiểm tra và hàng hỏng ở cùng thời điểm. Vì vậy, “lô L02 có 10” và “lô L02 bị cách ly 2” phải được diễn giải bằng một trong hai mô hình nhất quán:

- Tổng 10, trong đó tốt 8 và cách ly 2; hoặc
- Hai số dư tách biệt: tốt 8, cách ly 2, tổng được suy ra là 10.

Không cộng “tổng lô 10” với “cách ly 2” để ra 12. Các dòng tổng và các dòng thành phần không được coi là những nguồn hàng độc lập.

Hàng không quản lý lô vẫn cần cách thể hiện rõ “không áp dụng lô”. Không tự tạo một lô “chưa biết” để che việc thiếu thông tin của một mặt hàng bắt buộc truy vết. Với hàng bắt buộc biết lô nhưng chứng từ thiếu, đó là ngoại lệ cần xử lý trước khi cho phép bán theo chính sách.

### 2.4. Tình trạng chất lượng phải được định nghĩa bằng quyền thao tác

Các nhãn như `GOOD`, `QUARANTINE`, `DAMAGED` chỉ có ích khi gắn với quyền và điều kiện cụ thể. Trong ví dụ của bài:

| Tình trạng | Ý nghĩa | Được tính vào hàng đủ điều kiện bán mới? | Có thể chuyển đi đâu? |
| :--- | :--- | :--- | :--- |
| `GOOD` | Đã được chấp nhận về chất lượng cho phạm vi bán tương ứng | Có, nếu các điều kiện khác cũng đạt | Giữ cho đơn, xuất, điều chuyển hoặc đổi chất lượng theo quyết định hợp lệ |
| `QUARANTINE` | Đang cách ly hoặc chờ kiểm tra | Không | Sang tốt, hỏng hoặc xử lý khác sau quyết định có thẩm quyền |
| `DAMAGED` | Đã xác định hỏng, không đủ chuẩn bán thông thường | Không | Sửa chữa, loại bỏ hoặc kênh xử lý riêng nếu được phép |

“Đã về kho” không đồng nghĩa “đã tốt”. “Đã hoàn tiền” cũng không đồng nghĩa hàng trả đã nhập bán lại. Quyết định tiền và quyết định chất lượng có thể dựa trên những bằng chứng khác nhau, cần liên kết nhưng không được dùng thay cho nhau.

## 3. Tách số dư hàng, quyền giữ và điều kiện bán

### 3.1. Một hạt tồn tham chiếu

Với nhà bán quản lý theo chiếc và không có thêm chiều chủ sở hữu, một hạt số dư có thể là:

```text
Mã hàng + kho + lô + tình trạng chất lượng + đơn vị đo
```

Nếu có nhiều chủ sở hữu, vùng hàng hoặc quy tắc tách biệt bắt buộc, phải bổ sung chiều tương ứng. Chẳng hạn hàng ký gửi của bên A không tự được dùng để thực hiện nghĩa vụ của bên B chỉ vì cùng mã sản phẩm. Không mở rộng hạt dữ liệu vô hạn; chỉ thêm chiều khi nó làm thay đổi quyền sử dụng, truy vết hoặc kết quả đối chiếu.

Hạt số dư không phải toàn bộ mô hình. Một quyền giữ cần chỉ tới đơn, dòng, số lượng và phạm vi hàng mà nó bảo vệ. Một công việc lấy hàng cần biết phần vật lý đã chọn. Một giá trị hiển thị tồn trên trang bán là kết quả tổng hợp có phiên bản hoặc thời điểm quan sát. Không bắt một bản ghi số dư làm cả ba vai trò.

### 3.2. Không coi giữ tồn là hàng đã biến mất khỏi kho

Giả định bài này dùng mô hình:

- Hàng đang giữ cho đơn vẫn nằm trong tồn vật lý tại kho cho đến sự kiện xuất kho được ghi nhận.
- Quyền giữ làm giảm phần có thể nhận thêm, không tự làm giảm tồn vật lý.
- Khi xuất đúng phần đã giữ, tồn vật lý giảm và phần giữ tương ứng được kết thúc; không để cùng một lượng vừa bị trừ do xuất vừa còn bị trừ do giữ.

Ví dụ, kho có 10 chiếc tốt, đã giữ 3. Không có dự phòng thì còn có thể nhận thêm 7, không phải 4. Tính `10 − 3 − 3` do đọc cả “đã giữ” và “đã phân công lấy” như hai khoản độc lập là trừ trùng nếu phân công lấy chỉ chi tiết hóa ba chiếc đã giữ.

Hệ thống khác có thể chọn thời điểm ghi nhận xuất khác. Điều BA phải chốt là ý nghĩa của từng số, sự kiện chuyển số và tính bảo toàn, không áp một công thức chỉ đúng cho một phần mềm.

### 3.3. Giữ theo kho và gán lô sau: chỉ trừ một lần

Có hai cách tổ chức thường cần phân biệt:

| Cách giữ | Khi nhận đơn biết gì? | Khi kho làm việc biết thêm gì? | Rủi ro cần ngăn |
| :--- | :--- | :--- | :--- |
| Giữ cụ thể đến lô | Số lượng đã gắn kho, lô và tập chất lượng hợp lệ | Vị trí hoặc đơn vị vật lý được lấy | Đổi lô nhưng quên giải phóng phần giữ cũ |
| Giữ trong một tập đủ điều kiện | Đã dành lượng tại kho cho tập lô đáp ứng điều kiện | Chọn lô và phân chia số lượng khi lập công việc | Trừ giữ cấp kho rồi trừ thêm gán lô như hai nghĩa vụ |

Trong cách thứ hai, phần đã gán lô là **phân rã của cùng một quyền giữ**, không phải quyền giữ mới. Cần chứng minh:

```text
Lượng đã gán chi tiết + lượng còn chưa gán = lượng giữ đang hiệu lực
```

Phép tổng hợp tồn theo từng lô phải chỉ rõ xử lý phần chưa gán như thế nào. Không chia đều phần chưa gán rồi coi đó là sự thật vật lý. Nếu chưa biết phần nào của lô còn bán được, có thể trình bày giới hạn bằng chứng hoặc tính trên tập lô theo quy tắc cấp phát, thay vì công bố một số chính xác giả.

### 3.4. Dự phòng và hạn mức kênh không mặc nhiên là hai lần giảm

Một kho có thể giữ mức dự phòng vận hành, phân hạn mức cho kênh hoặc loại một nhóm hàng khỏi bán. BA phải hỏi các cơ chế đó có độc lập không.

Ví dụ, “dự phòng 1 chiếc cho bán tại quầy” và “hạn mức trực tuyến đã loại 1 chiếc cho bán tại quầy” có thể mô tả cùng một chính sách. Nếu vừa lấy hạn mức đã giảm rồi lại trừ dự phòng, phần trực tuyến bị giảm hai lần.

Trong các phép tính dưới đây, dự phòng được khai báo **một lần ở cấp mã hàng–kho**, không gắn vào từng lô; hàng đang giữ là nghĩa vụ độc lập với dự phòng. Khi xem từng lô, không tự trừ một chiếc dự phòng ở mỗi lô rồi cộng lên kho.

## 4. Tính tồn khả dụng theo đúng tập đủ điều kiện

### 4.1. Bước lọc có trước bước cộng

Để trả lời cho một yêu cầu mua, trước hết xác định tập hàng đủ điều kiện:

1. Đúng mã hàng và đơn vị khách mua.
2. Kho được phép phục vụ kênh, địa chỉ và cách thực hiện đã chọn.
3. Lô không bị chặn theo chính sách áp dụng; đáp ứng hạn dùng, xuất xứ hoặc cam kết khác nếu những điều kiện đó thực sự được quy định.
4. Tình trạng chất lượng được phép dùng cho loại đơn này.
5. Hàng thuộc chủ sở hữu và phạm vi mà đơn có quyền sử dụng.
6. Không nằm trong phạm vi đang bị khóa xử lý hoặc kiểm kê mà chính sách cấm nhận thêm.

Sau đó mới cộng số dư và trừ các quyền giữ, phần dự phòng hoặc ràng buộc độc lập có cùng phạm vi. Tách hai bước giúp giải thích “kho còn hàng nhưng đơn này không dùng được”.

Luồng sau mô tả quyết định cho một lần xác nhận mua. Nhánh không đủ hàng phải giữ được lý do và bằng chứng; một phép kiểm tra thành công trước đó chưa cấp quyền cho yêu cầu hiện tại.

```mermaid
flowchart TD
    A["Nhận biến thể, đơn vị và phương án giao đã xác nhận"] --> B["Xác định kho và tập lô được phép phục vụ"]
    B --> C["Lọc chất lượng, quyền sở hữu và quyết định chặn"]
    C --> D["Cộng các số dư vật lý không chồng lấn"]
    D --> E["Trừ giữ hiệu lực và dự phòng độc lập đúng một lần"]
    E --> F{"Đủ lượng tại điểm chốt quyết định?"}
    F -- "Không" --> G["Trả thiếu nguồn hoặc phương án cần khách chấp nhận"]
    F -- "Có" --> H["Ghi một quyền giữ gắn dòng đơn và lần xác nhận"]
    H --> I["Gán kho và lô như phân rã của quyền giữ"]
    I --> J["Xuất theo chứng từ và kết thúc đúng phần giữ"]
    J --> K["Nhận trả thực tế vào phạm vi kiểm tra nếu có"]
    K --> L{"Có quyết định chất lượng hợp lệ?"}
    L -- "Chưa" --> M["Giữ cách ly và không tăng khả dụng bán"]
    L -- "Có" --> N["Chuyển đúng lượng sang tốt hoặc hỏng và đối chiếu"]
```

Các bước nhận trả chỉ xảy ra khi có hồ sơ trả tương ứng; không phải điều kiện bắt buộc để kết thúc mọi lần bán. Nhánh hoàn tiền được đối chiếu riêng theo quyền đã duyệt và không tự thực hiện bước chuyển chất lượng.

### 4.2. Công thức tham chiếu và giới hạn áp dụng

Với một mã hàng tại một kho, trong mô hình đơn giản của bài:

```text
Hàng đủ điều kiện vật lý = tổng số dư GOOD thuộc các lô đủ điều kiện
Khả dụng nhận thêm thô = hàng đủ điều kiện vật lý
                        − giữ hiệu lực đã chiếm tập hàng đó
                        − dự phòng độc lập của phạm vi đang xét
Khả dụng nhận thêm công bố = tối đa của 0 và khả dụng nhận thêm thô
```

Công thức chỉ đúng khi:

- Các số dư thành phần không trùng nhau.
- Quyền giữ được trừ đúng một lần, kể cả đã phân rã xuống lô.
- Không có nghĩa vụ chưa được đưa vào phép tính.
- Cách tính và phạm vi dự phòng đã được chốt.
- Không trộn hàng đang đi đường với hàng đã nhận được phép bán ngay.

Giá trị thô âm phải được giữ như tín hiệu sai lệch để điều tra. Hiển thị 0 giúp không hứa thêm hàng, nhưng không được xóa bằng chứng đang thiếu một chiếc cho nghĩa vụ đã có.

### 4.3. Hàng sắp về và lời hứa nhận trước là một nhánh khác

Nếu nhà bán cho đặt trước, hàng sắp về có thể tham gia một mô hình cam kết theo ngày và mức tin cậy riêng. Không cộng 5 chiếc “dự kiến về” vào 3 chiếc “đã có” rồi hiển thị “giao ngay 8”. Cần xác định khách có chấp thuận chờ không, điều kiện nhận trước, cách xử lý chậm và quyền hủy/hoàn.

Tương tự, điều chuyển từ kho khác chưa được nhận không phải hàng vật lý sẵn tại kho đích. Có thể dùng nó để lập phương án thực hiện tương lai nếu chính sách cho phép, nhưng cần phân biệt với cam kết giao từ hàng đã có.

### 4.4. Chính sách lô phải nêu thời điểm kiểm tra

Với sản phẩm có hạn dùng giả định, “còn hạn lúc đặt” có thể chưa đủ. Chính sách có thể yêu cầu còn ít nhất một khoảng hạn dùng tại thời điểm dự kiến giao. BA phải chốt thời điểm và dữ liệu dùng để đánh giá.

Ví dụ độc lập: lô A còn 20 ngày tại ngày đặt, thời gian vận chuyển dự kiến 5 ngày, còn lô B còn 40 ngày. Nếu chính sách yêu cầu còn tối thiểu 30 ngày lúc giao thì A không đủ, B có thể đủ theo dữ kiện; không được cộng A vào tập hàng đáp ứng cam kết. Đây là chính sách minh họa, không phải một ngưỡng chung cho mọi loại hàng.

Nếu lịch giao thay đổi, cần đánh giá lại điều kiện của lô đã chọn và cách giải quyết nghĩa vụ đã chấp nhận. Không âm thầm đổi sản phẩm hoặc giảm chất lượng để làm cho tồn có vẻ đủ.

## 5. Bộ dữ liệu cần để giải thích một con số tồn

### 5.1. Các đối tượng nghiệp vụ tối thiểu

| Đối tượng | Nội dung cần nhận diện | Câu hỏi phải trả lời được |
| :--- | :--- | :--- |
| Mã hàng | Mã bất biến, biến thể, đơn vị, quan hệ với sản phẩm bán | Có đúng món khách đã chọn không? |
| Kho và vị trí | Mã nơi quản lý, phạm vi phục vụ, quan hệ vị trí | Hàng ở đâu và có dùng cho đơn này không? |
| Lô | Mã lô nghiệp vụ, mã nhà cung cấp nếu có, nguồn và thuộc tính truy vết | Có truy được nguồn và điều kiện của nhóm hàng không? |
| Số dư theo chất lượng | Mã hàng–kho–lô–tình trạng–đơn vị, số lượng, thời điểm/phiên bản | Từng phần hàng đang ở trạng thái nào? |
| Biến động hàng | Chứng từ nguồn, loại tác động, từ/đến, lượng, người hoặc nguồn xác nhận | Vì sao số dư thay đổi? |
| Quyền giữ | Đơn/dòng, lượng hiệu lực, phạm vi cấp phát, điều kiện kết thúc | Đã hứa phần hàng nào cho ai? |
| Phân bổ giữ chi tiết | Quan hệ với quyền giữ, kho/lô/vị trí và lượng | Đây là nghĩa vụ mới hay chi tiết của nghĩa vụ cũ? |
| Quyết định chất lượng | Phạm vi kiểm tra, kết quả, người duyệt, căn cứ và hiệu lực | Vì sao được hoặc không được bán lại? |
| Chính sách khả dụng | Phạm vi, bộ điều kiện, dự phòng, thời điểm hiệu lực | Phép tổng hợp đang dùng quy tắc nào? |

Không cần biến bảng này thành thiết kế cơ sở dữ liệu ngay. Trước hết dùng nó để thống nhất nghĩa nghiệp vụ, dữ liệu đầu vào và những câu hỏi nghiệm thu. Tên trường có thể thay đổi; quan hệ và khả năng truy vết không được mất.

### 5.2. Phân biệt thời điểm xảy ra và thời điểm biết

Một kiện hàng có thể đã được kho nhận nhưng thông báo đến hệ thống bán chậm. Một quyết định cách ly có thể có hiệu lực trước khi màn hình tồn cập nhật. Vì vậy, bản ghi cần đủ căn cứ phân biệt:

- Thời điểm nghiệp vụ được xác nhận theo nguồn.
- Thời điểm hệ thống tiếp nhận.
- Phiên bản hoặc thứ tự có ý nghĩa trong phạm vi nguồn.
- Tham chiếu chứng từ và tác động đã được áp dụng.

Không coi bản tin đến cuối cùng là sự thật mới nhất chỉ vì nó mới đến. Khi hai nguồn mâu thuẫn, phải đưa về quy tắc nguồn có thẩm quyền và luồng đối chiếu, không cộng cả hai lần nhập hoặc chọn số lớn hơn cho dễ bán.

### 5.3. Chất lượng là chiều phân loại; giữ là một quyền sử dụng

Có thể có số dư tốt 6, trong đó giữ 2. “Tốt” và “đã giữ” không loại trừ nhau. Một cách mô tả hợp lệ là:

| Chất lượng | Vật lý | Trong đó đang giữ hiệu lực | Có thể dùng cho bán mới trước dự phòng |
| :--- | ---: | ---: | ---: |
| Tốt | 6 | 2 | 4 |
| Cách ly | 2 | 0 | 0 theo chính sách không được bán |

Không thêm một dòng “đã giữ 2” vào cột vật lý rồi cộng `6 + 2 + 2`. Nếu hệ thống biểu diễn trạng thái tồn bằng một mô hình khác, vẫn phải chứng minh các nhóm cộng có loại trừ nhau hay chỉ là quan hệ “trong đó”.

## 6. Luồng nghiệp vụ theo từng loại biến động

### 6.1. Nhận hàng và kiểm tra

Khi nhận hàng, cần biết số đã nhận thực tế, lô, nơi nhận và chất lượng ban đầu theo quy trình. Nếu hàng phải kiểm tra, số lượng có thể vào cách ly trước. Chỉ quyết định kiểm tra hợp lệ mới chuyển phần đạt sang tốt.

Nhận 10, kiểm tra đạt 8 và không đạt 2 không tạo tổng 20. Đó là một lần tăng vật lý 10 và một lần phân loại hoặc chuyển chất lượng, tùy mô hình đã chốt. Chứng từ phải cho phép truy lại 8 và 2 thuộc lần nhận nào.

### 6.2. Giữ và gán hàng cho đơn

Tại điểm chấp nhận giữ, phải kiểm tra lại khả dụng trên tập hàng liên quan. Giá trị vừa hiển thị ở trang sản phẩm chỉ là quan sát trước đó, không phải bằng chứng cấp quyền cuối cùng.

Giữ cho hai chiếc phải gắn dòng đơn và danh tính lần xác nhận mua. Nếu cùng yêu cầu được gửi lại, trả kết quả giữ cũ hoặc tiếp tục nghĩa vụ đang có, không giữ thêm hai chiếc. Nếu khách thực sự mua lần nữa, đó là một ý định mới và phải kiểm tra lại tồn hiện tại.

### 6.3. Xuất từ đúng phần đã giữ

Khi lấy và xuất hàng, lô thực tế phải đáp ứng ràng buộc của quyền giữ và cam kết khách. Nếu đổi từ L01 sang L02, cần cập nhật liên kết cấp phát có kiểm soát. Không để quyền giữ L01 tiếp tục hiệu lực trong khi L02 cũng bị trừ cho cùng một chiếc.

Sự kiện xuất phải giảm đúng số dư vật lý, kết thúc phần giữ tương ứng và liên kết dòng thực hiện. Một thông báo xuất lặp cho cùng chứng từ không được làm kho âm hoặc tăng số đã giao. Hai chứng từ xuất thật khác nhau không được gộp chỉ vì trùng lượng.

### 6.4. Chuyển kho và chuyển tình trạng chất lượng

Chuyển một chiếc tốt từ kho A sang kho B không làm tổng hàng vật lý toàn mạng tăng. Tuy nhiên, có thể có giai đoạn hàng đang đi đường: nguồn đã giảm, đích chưa được nhận. Tổng số dư tại các kho đang nhận giữ có thể giảm trong giai đoạn này; khi cộng cả phạm vi hàng đi đường thì lượng chuyển vẫn phải bảo toàn. Cần có trạng thái hoặc phạm vi trung gian đủ để đối chiếu, không cho cả hai kho cùng nhận đơn từ cùng chiếc hàng.

Chuyển hai chiếc từ tốt sang cách ly trong cùng kho, cùng lô không đổi tổng vật lý nhưng làm giảm tập đủ bán. Cần xem hai chiếc đó có đang gắn quyền giữ không. Nếu có, phải xử lý nghĩa vụ: cấp lại từ hàng hợp lệ khác nếu đủ điều kiện hoặc mở ngoại lệ thiếu hàng. Không xóa quyền giữ để phép tính đẹp rồi bỏ quên đơn đã được chấp nhận.

### 6.5. Hủy và trả hàng

Hủy trước xuất có thể kết thúc quyền giữ hợp lệ. Phần hàng vẫn nằm trong kho không cần “nhập thêm” một lần nữa. Hủy sau khi đã xuất không được dùng cùng thao tác giải phóng giữ để tăng tồn vật lý.

Trả hàng là luồng khác: phải nhận thực tế, đối chiếu nguồn hàng và phân loại. Một chiếc được nhận trả vào cách ly chưa làm tăng khả dụng bán. Nếu khách được hoàn tiền trước khi gửi hàng theo chính sách, giao dịch hoàn vẫn không tự chứng minh hàng đã về.

## 7. Ví dụ hoàn chỉnh: cùng một mã hàng ở hai kho, ba lô và ba mức chất lượng

### 7.1. Dữ kiện ban đầu

Nhà bán quản lý áo `AO-X-XANH-M` theo chiếc. Cả hai kho được phục vụ kênh trực tuyến nhưng việc chọn kho phải phù hợp phương án giao khách đã chấp nhận. Không cho dùng cỡ L thay cỡ M. Hàng tốt mới được bán mới; không có đặt trước hoặc lấy hàng đi đường để giao ngay.

Ảnh chụp S0 của riêng mã áo cỡ M:

| Kho | Lô | Chất lượng | Vật lý | Giữ hiệu lực đã gán lô | Chưa giữ |
| :--- | :--- | :--- | ---: | ---: | ---: |
| K-HN | L01 | Tốt | 6 | 2 | 4 |
| K-HN | L02 | Tốt | 4 | 1 | 3 |
| K-HN | L02 | Cách ly | 2 | 0 | 2, nhưng không được bán |
| K-HCM | L03 | Tốt | 5 | 1 | 4 |
| K-HCM | L03 | Hỏng | 1 | 0 | 1, nhưng không được bán |

Dự phòng độc lập là **1 chiếc tại mỗi kho**, tính một lần trên tổng tập tốt của mã áo. Toàn bộ giữ hiện tại đã gán lô, không có giữ cấp kho chưa gán. Các khoản giữ cũ hợp lệ và chưa xuất.

Đối chiếu S0:

- Vật lý K-HN: `6 + 4 + 2 = 12`.
- Vật lý K-HCM: `5 + 1 = 6`.
- Vật lý toàn mạng: `12 + 6 = 18`.
- Tốt toàn mạng: `6 + 4 + 5 = 15`.
- Giữ hiệu lực: `2 + 1 + 1 = 4`.
- Khả dụng nhận thêm K-HN: `10 − 3 − 1 = 6`.
- Khả dụng nhận thêm K-HCM: `5 − 1 − 1 = 3`.
- Tổng khả dụng theo hai kho là 9 khi phạm vi phục vụ cho phép cộng; không suy rằng mọi đơn 9 chiếc đều có phương án giao hợp lệ.

L02 có tổng 6 chiếc nhưng chỉ 4 tốt. Lấy “tổng lô 6” làm hàng bán mới sẽ thừa hai chiếc. Nếu trừ dự phòng 1 ở cả L01 và L02, K-HN chỉ còn 5 thay vì 6, vì một chính sách đã bị trừ hai lần.

### 7.2. Đơn được chấp nhận và gán hai lô

Khách xác nhận đơn O-2103 gồm:

| Dòng | Hàng | Lượng | Giá trước giảm | Giảm được phân bổ | Giá trị hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: |
| L1 | AO-X-XANH-M | 2 | 600.000 | 60.000 | 540.000 |
| L2 | BINH-Y-500 | 1 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | Hai mã hàng khác nhau | 3 | 800.000 | 80.000 | 720.000 |

Phí giao 30.000 đồng cho toàn đơn; tổng phải trả và đã thu thành công là **750.000 đồng**. Giả định giảm giá đã được chốt theo dòng, chia đều hai áo nên mỗi áo thực trả 270.000 đồng. Trả một áo không tính lại ưu đãi của phần giữ, không hoàn phí giao trong ca này.

`BINH-Y-500` có nguồn đủ điều kiện riêng đã được xác minh cho ca; không cộng một chiếc bình vào số lượng áo. Phần dưới chỉ đối chiếu sổ áo để giữ rõ hạt dữ liệu.

Phương án được chấp nhận là thực hiện L1 từ K-HN. Quyền giữ H-O2103-L1 có lượng 2 và được phân rã:

| Phân bổ | Quyền giữ nguồn | Kho | Lô | Chất lượng | Lượng |
| :--- | :--- | :--- | :--- | :--- | ---: |
| HA | H-O2103-L1 | K-HN | L01 | Tốt | 1 |
| HB | H-O2103-L1 | K-HN | L02 | Tốt | 1 |

Sau giữ, vật lý chưa đổi. Giữ K-HN tăng từ 3 lên 5; khả dụng nhận thêm K-HN còn `10 − 5 − 1 = 4`. Hai phân bổ là chi tiết của quyền giữ 2, không được trừ thêm 2 lần nữa ở đầu kho.

Khách gửi lại cùng yêu cầu xác nhận mua. Kết quả vẫn là O-2103 với H-O2103-L1 và hai phân bổ trên. Không có quyền giữ thứ hai, không dùng mã giảm thêm và không khởi tạo khoản thu độc lập lần hai.

### 7.3. Xuất hai áo và kết thúc đúng phần giữ

Kho xuất một áo L01 và một áo L02 theo hai phân bổ đã xác nhận. Sau khi hai tác động được ghi nhận đúng một lần:

| Kho–lô–chất lượng | Vật lý sau xuất | Giữ còn hiệu lực | Ghi chú |
| :--- | ---: | ---: | :--- |
| K-HN–L01–Tốt | 5 | 2 | Đã giảm một vật lý và kết thúc giữ HA |
| K-HN–L02–Tốt | 3 | 1 | Đã giảm một vật lý và kết thúc giữ HB |
| K-HN–L02–Cách ly | 2 | 0 | Không liên quan việc xuất |

Giữ cũ của các đơn khác vẫn là 3. H-O2103-L1 đã hoàn tất cấp phát cho hai áo, không còn chiếm khả dụng. Khả dụng K-HN là `(5 + 3) − (2 + 1) − 1 = 4`.

Khả dụng không đổi so với ngay sau giữ, vì hai chiếc chuyển từ “vật lý đang giữ” sang “đã xuất”; chúng đã không còn khả dụng từ trước. Nếu khả dụng tụt thêm xuống 2 chỉ vì xuất đúng hàng đã giữ, cần tìm việc còn giữ trùng hoặc trừ xuất hai lần.

### 7.4. Một áo trả về, hoàn tiền và chất lượng được quyết định riêng

Khách trả một áo thuộc L01 trong lần giao của O-2103. Bằng chứng nguồn đã được đối chiếu; kho nhận thực tế vào cách ly. Ở mốc R0:

- K-HN–L01–Tốt vẫn là 5, giữ 2.
- Có thêm K-HN–L01–Cách ly 1.
- Vật lý áo toàn mạng tăng từ 16 sau xuất lên 17 sau nhận trả.
- Khả dụng K-HN vẫn là 4 vì chiếc vừa về chưa đạt điều kiện bán.

Chính sách ca cho phép duyệt hoàn áo này sau khi xác minh quyền trả, độc lập với kết quả có bán lại được không. Khoản hoàn RF-O2103-L1 là **270.000 đồng** về khoản thu gốc. Khi RF đang chờ, không tạo một khoản hoàn nghiệp vụ khác cho cùng một áo; khi thành công, tổng hoàn là 270.000 và thu ròng là `750.000 − 270.000 = 480.000`.

Thu ròng 480.000 đối chiếu với áo khách giữ 270.000, bình 180.000 và phí giao 30.000. Không dùng giá danh mục hiện tại hay chất lượng hàng trả để tự đổi khoản hoàn đã xác lập trong ca.

Sau kiểm tra, chiếc áo trả được chấp thuận chuyển từ cách ly sang tốt. Chuyển chất lượng làm:

- K-HN–L01–Cách ly giảm 1 về 0.
- K-HN–L01–Tốt tăng từ 5 lên 6.
- Tổng vật lý không đổi, vẫn 17 toàn mạng.
- Khả dụng K-HN tăng từ 4 lên `(6 + 3) − 3 − 1 = 5`.

Nếu chiếc đó bị xác định hỏng, nó chuyển sang nhóm hỏng thay vì tốt; vật lý vẫn 17 nhưng khả dụng không tăng. Hai nhánh không được cộng dồn. Hoàn tiền thành công không tự chọn nhánh chất lượng.

### 7.5. Bảng đối chiếu cuối ca chính

Ca chính kết thúc theo nhánh hàng trả đạt tốt:

| Chỉ tiêu của riêng áo cỡ M | S0 | Sau giữ mới | Sau xuất | Sau nhận trả cách ly | Sau duyệt tốt |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Vật lý toàn mạng | 18 | 18 | 16 | 17 | 17 |
| Tốt toàn mạng | 15 | 15 | 13 | 13 | 14 |
| Giữ hiệu lực toàn mạng | 4 | 6 | 4 | 4 | 4 |
| Khả dụng K-HN | 6 | 4 | 4 | 4 | 5 |
| Khả dụng K-HCM | 3 | 3 | 3 | 3 | 3 |
| Khả dụng cộng hai kho theo phạm vi cho phép | 9 | 7 | 7 | 7 | 8 |

Một bảng như vậy giúp kiểm tra rằng giữ không giảm vật lý, xuất không giải phóng thêm hàng để bán, nhận trả cách ly chưa tăng khả dụng và chuyển tốt không tăng tổng vật lý.

### 7.6. Vì sao chọn các ranh giới này?

1. **Giữ mã hàng đến biến thể:** cỡ L không đáp ứng yêu cầu cỡ M; tổng ở cấp sản phẩm chỉ có giá trị mô tả, không dùng để chốt quyền nhận đơn.
2. **Tách lô và chất lượng:** L02 đồng thời có hàng tốt và cách ly. Gắn một nhãn duy nhất cho cả lô sẽ hoặc chặn oan hàng tốt, hoặc bán nhầm hàng chưa kiểm tra.
3. **Dự phòng ở cấp kho, giữ là một nghĩa vụ có phân rã:** tránh trừ dự phòng theo từng lô và tránh trừ cả quyền giữ cha lẫn phân bổ con.
4. **Giữ lịch sử nguồn khi trả:** áo trả thuộc L01 được nối về lần giao. Nếu chưa xác định được lô, cần ngoại lệ truy vết; không đoán lô đang cần tăng tồn.
5. **Tách tiền khỏi chất lượng:** cùng một quyết định hoàn hợp lệ có thể đi cùng nhánh nhập tốt hoặc nhánh hỏng; không làm hàng tăng khả dụng chỉ vì đã chuyển tiền cho khách.

## 8. Những tình huống biên phải đặc tả trước khi nghiệm thu

### 8.1. Hai người mua đơn vị đủ điều kiện cuối

Xét ca độc lập: một tập hàng hợp lệ chỉ còn một chiếc có thể nhận thêm sau mọi giữ và dự phòng. Khách A và B cùng nhìn thấy còn một.

Tại điểm chốt giữ, kết quả hợp lệ là tổng giữ mới không vượt một. Có thể A thắng và B không có hàng, hoặc ngược lại theo quy tắc đã chọn; không có hai quyền giữ cùng hiệu lực cho chiếc cuối. Phản hồi cho bên thua không được hứa đã xác nhận chỉ vì yêu cầu đã được nhận.

Nếu bên thua đã có một khoản thu đến muộn, tiền đó phải vào nhánh xử lý riêng theo chính sách: xác minh, hoàn hoặc xin khách chấp nhận phương án mới nếu phù hợp. Nó không tạo thêm hàng và không tự tước quyền giữ hợp lệ của bên thắng.

Đối chiếu gửi lại cần bao phủ riêng bốn hiệu ứng: số đơn, lượng giữ, lượt ưu đãi và khoản thu. Chỉ kiểm tra “còn một mã đơn” có thể bỏ sót một mã đơn đã chiếm tồn hai lần.

### 8.2. Lô đang giữ bị cách ly

Kho có lô L10 tốt 3, đã giữ 2, không có hàng thay thế. Một quyết định có thẩm quyền cách ly cả 3. Sau quyết định, tập đủ bán của lô bằng 0 nhưng vẫn có nghĩa vụ với hai chiếc đã được hứa.

Không thể sửa lịch sử bằng cách xóa giữ và coi không có vấn đề. Cần:

- Chặn nhận thêm từ lô theo hiệu lực quyết định.
- Đánh dấu những phân bổ và đơn bị ảnh hưởng.
- Tìm nguồn khác đáp ứng cùng cam kết và quyền thay thế.
- Nếu không đủ, mở ngoại lệ thiếu hàng, xác định người xử lý và thông tin cần gửi khách.
- Chỉ giải phóng hoặc chuyển nghĩa vụ khi có kết quả hợp lệ; không để hai kho cùng giữ cho cùng phần đơn mà không biết quan hệ thay thế.

Phân loại quyền giữ “không còn được bảo đảm bởi hàng tốt” phải hiện rõ. Nếu ép mọi giữ phải nằm trong nhóm tốt, cần một đối tượng nghĩa vụ chưa được đáp ứng để không làm mất hai chiếc đã hứa.

### 8.3. Không biết lô của hàng trả

Khách trả đúng mã hàng nhưng nhãn lô không đọc được. Có hai câu hỏi riêng: có đủ căn cứ giải quyết quyền lợi khách không, và có đủ căn cứ đưa hàng trở lại tập được bán không?

Theo chính sách giả định, có thể duyệt hoàn nếu chứng từ mua và quyền trả đạt, trong khi hàng vẫn ở cách ly chờ truy vết. Không tự gán lô L01 vì L01 đang thiếu. Nếu mặt hàng không yêu cầu lô, áp dụng chính sách không quản lý lô thay vì giả vờ có bằng chứng lô.

### 8.4. Một lô trải ở nhiều kho

Lô L20 có 4 chiếc tại K1 và 6 tại K2. Chặn lô toàn mạng có thể ảnh hưởng cả 10; điều chỉnh kiểm kê tại K1 chỉ được tác động đúng phần K1. Cần phân biệt phạm vi quyết định: lô toàn cục, mã hàng–lô, hay mã hàng–kho–lô.

Thông báo “L20 giảm 2” không đủ để cập nhật nếu thiếu kho, loại tác động và chứng từ nguồn. Không lấy phần giảm đó trừ ở tất cả kho.

### 8.5. Bán đa kênh từ cùng nguồn hàng

Cửa hàng trực tuyến và quầy có thể nhìn cùng số dư. Nếu cả hai được nhận đơn tự do từ cùng 5 chiếc mà không có quyền cấp phát chung hoặc hạn mức độc lập được bảo đảm, tổng cam kết có thể vượt hàng.

Hai hướng có thể hợp lệ: kiểm tra và giữ trên một nguồn quyền dùng chung; hoặc cấp hạn mức kênh thật sự không chồng lấn và quản lý điều chuyển hạn mức. Một nhãn “online 5, cửa hàng 5” không chứng minh có 10 chiếc. Cần kiểm tra tổng quyền đã cấp, không chỉ tổng số hiển thị.

### 8.6. Sai lệch kiểm kê và tồn thô âm

Kiểm kê xác nhận chỉ còn 2 chiếc tốt trong khi giữ hiệu lực 3. Khả dụng nhận thêm bị chặn về 0, nhưng hệ thống vẫn phải cho biết thiếu một chiếc so với nghĩa vụ.

Không điều chỉnh giảm số giữ của khách để làm số dư hết âm nếu chưa giải quyết nghĩa vụ. Cũng không tăng vật lý bù một chiếc không có chứng từ. Hồ sơ sai lệch cần nêu phạm vi kho/lô/chất lượng, số trước/sau, nguồn xác nhận và đơn bị ảnh hưởng.

## 9. Cạnh tranh, thông báo lặp và đính chính

### 9.1. Quyết định phải dựa trên cùng một bức tranh đủ tin cậy

Khi hai yêu cầu cùng dùng hàng cuối, “đọc tồn rồi ghi giữ” là hai hành động nghiệp vụ có thể bị xen kẽ. Đặc tả phải yêu cầu kết quả bảo toàn tổng quyền giữ trên tập hàng, không chỉ mô tả từng màn hình riêng rẽ.

Không nhất thiết BA chọn kỹ thuật khóa cụ thể. BA cần chốt:

- Phạm vi tranh chấp là mã hàng–kho, lô hay tập cấp phát nào.
- Điểm quyết định có hiệu lực và dữ liệu phải còn đúng tại điểm đó.
- Kết quả khi nguồn đã thay đổi.
- Quy tắc cùng ý định gửi lại so với ý định mới.
- Bằng chứng dùng để chứng minh chỉ có một kết quả hiệu lực.

### 9.2. Nhận cùng chứng từ nhiều lần không tạo nhiều biến động

Một chứng từ nhận trả RT-01 có hai lần gửi thông báo, thậm chí hai mã thông báo khác nhau. Nếu cả hai mô tả cùng tác động nhận một chiếc tại cùng phạm vi, chỉ ghi tăng vật lý một lần. Cần nhận diện tác động nghiệp vụ, không chỉ chống trùng mã thông báo.

Ngược lại, RT-01 và RT-02 là hai lần nhận trả thật của hai đơn vị khác nhau thì không được gộp chỉ vì cùng mã hàng và cùng số lượng. Phải có tham chiếu hồ sơ trả, phần lượng và chứng từ riêng đủ để phân biệt.

### 9.3. Đính chính khác phát lại bản tin cũ

Bản tin cũ “chất lượng tốt” tới sau quyết định cách ly không tự khôi phục quyền bán. Nhưng một quyết định giải cách ly có thẩm quyền và đủ căn cứ có thể làm thay đổi hiện tại.

Đặc tả cần giữ lịch sử cả quyết định cách ly và giải cách ly, phạm vi, căn cứ, người hoặc nguồn được phép và hiệu lực. Không dùng nguyên tắc “không lùi trạng thái” để bỏ qua mọi đính chính hợp lệ; cũng không dùng “thông báo mới nhất” để chấp nhận mọi cập nhật đến muộn.

## 10. Màn hình và đầu ra để vận hành không đọc sai tồn

### 10.1. Trang bán cần số phục vụ quyết định của khách

Trang sản phẩm có thể hiển thị “còn hàng”, mức lượng hoặc giới hạn mua, tùy thiết kế. Dù hiển thị thế nào, số đó phải thuộc đúng biến thể và phạm vi phục vụ. Nếu địa chỉ chưa biết, cần tránh thể hiện một lời hứa giao chắc chắn vượt thông tin hiện có.

Khi chuyển địa chỉ hoặc phương án giao, tập kho đủ điều kiện có thể đổi. Cần kiểm tra lại trước chấp nhận. Không lấy số khả dụng cũ để giữ giá, ưu đãi và hàng trong khi thực tế chưa có quyền giữ nào được cấp.

### 10.2. Nhân viên cần thấy phân rã và lý do loại

Một màn hình vận hành hữu ích không chỉ có “18 trong kho, 9 khả dụng”. Nó cần cho phép giải thích:

| Phần hiển thị | Ý nghĩa trong S0 của ca chính |
| :--- | :--- |
| Vật lý toàn mạng | 18 chiếc áo cỡ M, gồm cả chất lượng không được bán |
| Tốt | 15 chiếc |
| Đang giữ | 4 chiếc trong tập tốt |
| Dự phòng | 2 chiếc, mỗi kho một, không phải mỗi lô một |
| Cách ly/hỏng | 3 chiếc chưa được dùng cho bán mới |
| Nhận thêm theo kho | K-HN 6, K-HCM 3 |
| Điều kiện sử dụng | Chỉ cộng theo phương án phục vụ được phép, không hứa giao một kho từ tổng hai kho |

Nhân viên bán không nhất thiết được xem toàn bộ thông tin nhà cung cấp hoặc dữ liệu đơn khác. Có thể hiển thị tổng giữ và lý do không khả dụng theo quyền; quyền điều chỉnh tồn hoặc giải cách ly phải riêng với quyền xem.

### 10.3. Báo cáo cần tránh cộng lặp cấp tổng và chi tiết

Khi báo cáo có tổng sản phẩm, tổng mã hàng, tổng kho và chi tiết lô, cần đánh dấu cấp tổng hợp. Người dùng xuất bảng không được vô tình cộng cả dòng “K-HN tổng 12” và ba dòng thành phần ra 24.

Các số “trong đó đã giữ”, “trong đó đã gán lô” cũng phải phân biệt với các nhóm loại trừ nhau. Đối với kiểm toán nội bộ hoặc đối soát, cho phép truy từ một số tổng xuống chứng từ nguồn và quyền giữ liên quan trong phạm vi được phép.

## 11. Tiêu chí nghiệm thu theo kết quả nghiệp vụ

Các tiêu chí dưới đây dùng dữ kiện ca chính và các ca độc lập đã nêu. Mỗi ca phải khởi tạo trạng thái riêng hoặc nói rõ tiếp nối mốc nào; không cộng các nhánh giả định.

| Mã | Cho trước | Khi | Kết quả phải quan sát được |
| :--- | :--- | :--- | :--- |
| AC01 | Khách chọn AO-X-XANH-M, kho chỉ còn cỡ L | Kiểm tra khả năng chấp nhận | Không dùng cỡ L làm bằng chứng đủ cỡ M; nếu có thay thế phải qua luồng riêng |
| AC02 | S0 của áo cỡ M | Tổng hợp vật lý và khả dụng | Vật lý 18; tốt 15; giữ 4; khả dụng theo hai kho 6 và 3, có điều kiện cộng rõ |
| AC03 | L02 ở K-HN tốt 4, cách ly 2 | Chọn nguồn bán mới | Chỉ tập tốt tham gia, không dùng cả tổng lô 6 |
| AC04 | K-HN có hai lô tốt và dự phòng cấp kho 1 | Tính khả dụng S0 | Trừ dự phòng một lần, kết quả 6, không phải 5 |
| AC05 | Giữ H-O2103-L1 lượng 2 đã có HA/HB | Tổng hợp quyền giữ | Tổng nghĩa vụ mới là 2, không cộng thành 4 do tính cả cha lẫn con |
| AC06 | Cùng yêu cầu xác nhận O-2103 được gửi lại | Tiếp nhận lần nữa | Cùng đơn và quyền giữ; không thêm giữ, lượt ưu đãi hoặc khoản thu độc lập |
| AC07 | Hai áo O-2103 đã giữ và được xuất đúng một lần | Cập nhật số dư | Vật lý toàn mạng 16; giữ còn 4; khả dụng K-HN vẫn 4 |
| AC08 | Chứng từ xuất được phát lại | Tiếp nhận thêm thông báo | Số dư, số đã xuất và giữ kết thúc không đổi lần hai |
| AC09 | Một áo L01 trả vào cách ly | Nhận thực tế đúng một lần | Vật lý toàn mạng 17, khả dụng K-HN vẫn 4 |
| AC10 | Áo trả cách ly được duyệt tốt | Chuyển chất lượng | Tổng vật lý không đổi; khả dụng K-HN tăng lên 5; có vết quyết định |
| AC11 | Áo trả được hoàn theo chính sách ca | Hoàn thành công và nhận lại thông báo cùng khoản hoàn | Tổng hoàn 270.000, thu ròng 480.000; không nhân đôi tiền hoặc tự tăng tồn tốt |
| AC12 | Ca độc lập chỉ còn một chiếc đủ điều kiện | Hai ý định mới cùng chốt | Tổng giữ mới hiệu lực không vượt 1; bên không có hàng nhận kết quả rõ |
| AC13 | Một lô đã giữ bị cách ly | Quyết định có hiệu lực | Chặn bán thêm và nhận diện nghĩa vụ thiếu nguồn; không xóa lịch sử giữ để che thiếu |
| AC14 | Nhận đúng mã hàng trả nhưng chưa xác định lô bắt buộc | Xử lý nhận trả | Hàng vào phạm vi chờ truy vết; không tự gán lô hoặc nhập tốt thiếu căn cứ |
| AC15 | Cùng lô tồn ở hai kho | Điều chỉnh kiểm kê một kho | Chỉ phạm vi có chứng từ thay đổi; không trừ toàn mạng ở cả hai kho |
| AC16 | Hàng nhận trước hoặc đi đường chưa đủ điều kiện giao ngay | Tính tồn giao ngay | Không cộng vào vật lý sẵn bán; nếu nhận trước phải thể hiện lời hứa và chính sách riêng |

Ngoài các kết quả đúng, cần kiểm tra cả kết quả bị từ chối hoặc chờ xử lý: thiếu quyền điều chỉnh, thiếu lô, thiếu chứng từ, không đủ hàng và mâu thuẫn nguồn. “Không làm gì” chỉ là kết quả đủ khi người vận hành biết vì sao và nghĩa vụ nào còn mở.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Gộp mọi biến thể vào tồn của sản phẩm | Xác nhận cỡ M từ hàng cỡ L | Giữ mã hàng/biến thể và đơn vị ở mọi quyết định giữ, xuất, trả |
| Cộng hàng tốt với tổng lô đã gồm hàng tốt | Tăng nguồn hàng giả | Chỉ cộng các thành phần loại trừ nhau; ghi rõ dòng tổng và “trong đó” |
| Coi lô là một trạng thái chất lượng duy nhất | Bán nhầm hàng cách ly hoặc khóa oan hàng tốt | Tách số dư theo lô và chất lượng, giữ quyết định phạm vi rõ |
| Trừ giữ cha và phân bổ lô con | Khả dụng thấp giả, mất cơ hội bán | Gắn phân bổ với cùng nghĩa vụ; chứng minh tổng phân rã bằng lượng giữ |
| Trừ dự phòng cấp kho ở từng lô | Càng nhiều lô càng mất nhiều khả dụng giả | Chốt cấp áp dụng, trừ một lần trong phép tổng hợp tương ứng |
| Xuất hàng nhưng không kết thúc giữ | Hàng đã đi vẫn tiếp tục chiếm khả dụng | Đối chiếu tác động vật lý và phần giữ theo chứng từ xuất |
| Hủy phần đã xuất rồi tăng lại tồn như hủy trước xuất | Bán lại hàng chưa về | Tách giải phóng quyền giữ khỏi nhận hàng vật lý trở lại |
| Nhập tốt ngay khi hoàn tiền | Có tồn bán khi hàng chưa về hoặc còn lỗi | Nhận thực tế, truy nguồn và quyết định chất lượng bằng bằng chứng riêng |
| Đổi lô cho đơn bằng cách tạo giữ mới rồi bỏ quên giữ cũ | Chiếm hai phần hàng cho cùng nghĩa vụ | Quản lý thay thế hoặc chuyển cấp phát, kiểm tổng lượng hiệu lực |
| Dùng số tồn toàn mạng để hứa giao từ một kho | Không đủ một nguồn thực hiện đúng lời hứa | Kiểm phương án kho, tách giao và thời gian trước khi chấp nhận |
| Xóa giữ khi kiểm kê thiếu để đưa số âm về 0 | Nghĩa vụ khách biến mất khỏi báo cáo | Giữ số thiếu nguồn và hồ sơ ngoại lệ tới khi nghĩa vụ được giải quyết |
| Chỉ chống trùng mã thông báo nhập/xuất | Hai thông báo khác mã có thể áp cùng chứng từ hai lần | Nhận diện tác động nghiệp vụ và giữ liên kết chứng từ/nguồn/phạm vi |

## Bài thực hành

### Bài 1. Cùng kho nhưng khác biến thể và khác chất lượng

Dữ kiện của một kho duy nhất, đơn vị chiếc:

| Mã hàng | Lô | Chất lượng | Vật lý | Giữ hiệu lực |
| :--- | :--- | :--- | ---: | ---: |
| AO-A-M | LA | Tốt | 7 | 2 |
| AO-A-M | LA | Cách ly | 3 | 0 |
| AO-A-L | LB | Tốt | 5 | 1 |

Dự phòng AO-A-M là 1 ở cấp kho. Không có dự phòng cho AO-A-L. Khách muốn mua 5 chiếc cỡ M, không chấp thuận thay cỡ.

Yêu cầu: tính vật lý toàn kho, khả dụng từng mã; kết luận có nhận đủ yêu cầu từ kho này không; chỉ ra hai phép cộng/trừ sai có thể làm kết luận thay đổi.

<details>
<summary>Tự đối chiếu bài 1</summary>

Vật lý toàn kho là `7 + 3 + 5 = 15`, nhưng đó không phải số đáp ứng cỡ M. Khả dụng AO-A-M là `7 − 2 − 1 = 4`. AO-A-L là `5 − 1 = 4`. Không nhận đủ 5 cỡ M theo giả định.

Cộng 3 cách ly vào nguồn bán M sẽ báo sai 7 khả dụng. Cộng cả 4 khả dụng cỡ L sẽ báo sai có thể cung ứng 8 món theo yêu cầu cỡ M. Trừ thêm giữ 2 lần cũng sai theo hướng làm mất khả dụng. Một phương án khác chỉ được dùng nếu khách chấp nhận thay đổi rõ ràng và kiểm lại quyền hàng/giá, không tự coi đủ.

</details>

### Bài 2. Quyền giữ cấp kho được gán xuống hai lô

Mã `BINH-B` có 10 chiếc tốt trong kho: L1 có 6, L2 có 4. Đã có quyền giữ H1 lượng 3, sau đó gán L1 hai chiếc và L2 một chiếc; không có giữ khác hoặc dự phòng. H1 được xuất một chiếc thuộc L1, đồng thời kết thúc đúng một phần giữ. Thông báo xuất được gửi hai lần cho cùng một chứng từ.

Yêu cầu: tính khả dụng trước gán, sau gán và sau xuất; nêu lượng giữ còn hiệu lực và phân bổ còn lại; giải thích kết quả sau thông báo lặp.

<details>
<summary>Tự đối chiếu bài 2</summary>

Trước gán, vật lý 10 và giữ 3 nên khả dụng 7. Sau gán vẫn 7 vì gán chỉ chi tiết hóa H1; không trừ thêm 3.

Sau xuất một chiếc L1: vật lý L1 còn 5, L2 còn 4, tổng 9; giữ H1 còn 2 với L1 một chiếc và L2 một chiếc. Khả dụng vẫn `9 − 2 = 7`. Cùng chứng từ xuất được phát lại không giảm thêm vật lý hoặc giữ; nếu giảm thêm thì đã áp một tác động nghiệp vụ hai lần.

Nếu báo cáo muốn tính từng lô trước khi gán, phải nêu còn ba chiếc giữ chưa gán và quy tắc cấp phát; không bịa ra một số khả dụng chính xác riêng cho mỗi lô bằng cách chia đều ba chiếc.

</details>

### Bài 3. Hàng trả, chất lượng và tiền hoàn là ba bằng chứng khác nhau

Một đơn có hai món cùng mã giá 250.000 đồng/món; giảm cấp dòng 50.000 đồng chia đều; phí giao 20.000 đồng không hoàn trong ca. Đã thu đủ. Khách trả một món, được duyệt hoàn theo phần thực trả. Kho nhận món đó vào cách ly, sau kiểm tra xác định hỏng; không có nguồn bán thanh lý trong phạm vi bài. Không có tác động tồn nào khác. Phát lại thông báo nhận trả và thông báo hoàn cho cùng các chứng từ đã thành công.

Yêu cầu: tính tổng đã thu, tiền hoàn, thu ròng; mô tả thay đổi vật lý, tốt, cách ly và hỏng qua hai mốc; nêu khả dụng có tăng không và kết quả phát lại.

<details>
<summary>Tự đối chiếu bài 3</summary>

Tiền hàng là `2 × 250.000 − 50.000 = 450.000`; mỗi món thực trả 225.000. Tổng thu 470.000, hoàn một món 225.000, thu ròng 245.000, bằng món khách giữ 225.000 cộng phí 20.000.

Khi nhận trả: vật lý tăng 1, cách ly tăng 1, tốt không tăng. Khi quyết định hỏng: cách ly giảm 1, hỏng tăng 1, tổng vật lý không đổi tại bước phân loại. Khả dụng bán thông thường không tăng ở cả hai mốc. Khoản hoàn hợp lệ không làm món hỏng trở thành tốt.

Các phát lại cùng tác động nhận và cùng giao dịch hoàn không tăng thêm hàng, tiền hoàn hoặc quyền trả. Tổng hoàn vẫn 225.000. Cần truy từ quyền trả của một món tới chứng từ nhận và khoản hoàn, không chỉ nhìn số tổng đơn.

</details>

### Bài 4. Đặc tả một lô bị chặn sau khi đã hứa hàng

Mã `SP-C` tại K1 có lô LC tốt 4, đang giữ 3 cho ba đơn khác nhau. Không có dự phòng. K2 có LC tốt 2 chưa giữ, nhưng cùng lô đó bị một quyết định cách ly toàn mạng. K1 còn lô LD tốt 2 chưa giữ, được phép thay lô nếu khách vẫn nhận cùng mặt hàng và cam kết không đổi. Tất cả số liệu thuộc cùng thời điểm trước quyết định; chưa có xuất kho. Không cho đặt trước.

Yêu cầu: xác định nguồn có thể bán sau cách ly, số nghĩa vụ có thể cấp lại từ LD và phần chưa có nguồn; mô tả dữ liệu phải giữ; viết ít nhất ba tiêu chí nghiệm thu, trong đó một tiêu chí về gửi lại và một về quyền quyết định.

<details>
<summary>Tự đối chiếu bài 4</summary>

LC tại cả K1 và K2 đều bị loại khỏi tập bán vì phạm vi là toàn mạng, tổng 6 chiếc LC chuyển vào trạng thái bị chặn theo mô hình. Không được lấy hai chiếc LC tại K2 làm phương án thay thế. LD ở K1 có 2 tốt để cấp lại cho tối đa hai trong ba nghĩa vụ theo quy tắc phân xử đã công bố. Một nghĩa vụ còn thiếu nguồn; sau khi đã dành hai chiếc LD cho nghĩa vụ cũ, khả dụng cho đơn mới là 0.

Không tự chọn bỏ đơn nào nếu chưa có chính sách; đặc tả cần nêu tiêu chí ưu tiên hoặc người có quyền, kết quả và lý do. Phải giữ ba nghĩa vụ gốc, phân bổ LC bị ảnh hưởng, quyết định cách ly, hai cấp phát thay thế hợp lệ và một ngoại lệ chưa đáp ứng. Hai phân bổ thay thế không được giữ cùng lúc cả LC lẫn LD như hai nguồn thực hiện độc lập của cùng một phần đơn.

Ba tiêu chí có thể viết:

- Cho trước quyết định cách ly LC toàn mạng đã hiệu lực, khi nhận đơn mới hoặc tìm hàng thay thế, thì không dùng LC ở K1 hay K2 làm nguồn đủ chất lượng; lý do loại và phạm vi quyết định truy được.
- Cho trước đã có quyết định chuyển cấp phát cho hai nghĩa vụ, khi phát lại cùng yêu cầu hoặc chứng từ, thì tổng giữ hiệu lực ở LD vẫn 2 và không xuất hiện nghĩa vụ thứ tư; nghĩa vụ còn thiếu vẫn được theo dõi.
- Cho trước nhân viên chỉ có quyền xem tồn, khi yêu cầu giải cách ly hoặc thay đổi lượng kiểm kê, thì thao tác không được áp dụng; người được phép thực hiện phải cung cấp quyết định và căn cứ, không chỉ đổi nhãn.

Có thể thêm tiêu chí phát hiện tổng giữ chưa có nguồn, thông báo đúng khách bị ảnh hưởng và không thu thêm tiền chỉ vì đổi lô. Những tác động tới tiền hoặc quyền lợi chỉ được làm theo luồng nghiệp vụ đã cho phép.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao biết một lô có tổng 10 chiếc chưa đủ để kết luận có thể nhận thêm 10 chiếc cho một đơn?
2. Một quyền giữ cấp kho được gán xuống hai lô có làm tăng tổng nghĩa vụ giữ không? Cần đối chiếu quan hệ nào?
3. Vì sao xuất đúng hàng đã giữ có thể không làm thay đổi khả dụng nhận thêm dù vật lý đã giảm?
4. Một khoản hoàn thành công có chứng minh món hàng đã về và được bán lại không? Những bằng chứng nào còn phải kiểm tra?
5. Khi cách ly lô làm nguồn tốt không đủ bảo đảm các đơn cũ, vì sao không xóa giữ để đưa số khả dụng về 0?
6. Vì sao thông báo điều chỉnh lô đến sau cùng không mặc nhiên có quyền ghi đè trạng thái hiện tại ở mọi kho?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Tổng lô có thể gồm hàng khác chất lượng hoặc ở kho không phục vụ đơn; phần đủ điều kiện còn có giữ và dự phòng. Phải lọc đúng phạm vi rồi tính lượng chưa bị nghĩa vụ khác chiếm, không lấy tổng mô tả làm quyền nhận đơn.
2. Không, nếu hai phân bổ chỉ chi tiết hóa cùng quyền giữ. Tổng lượng đã gán cộng phần chưa gán phải bằng lượng giữ hiệu lực; cộng cả cha và con vào nghĩa vụ sẽ trừ trùng khả dụng.
3. Trong mô hình của bài, cùng một lượng được giảm khỏi vật lý và kết thúc giữ tại sự kiện xuất hợp lệ. Hiệu giữa vật lý đủ điều kiện và giữ vì thế có thể giữ nguyên; để giữ cũ tồn tại sau xuất sẽ làm khả dụng giảm sai lần hai.
4. Không. Cần chứng từ nhận thực tế gắn phần hàng nguồn và quyết định chất lượng có thẩm quyền. Tiền có thể được hoàn trước nhận hoặc cho món hỏng theo chính sách; hai việc đó không tạo hàng tốt trong kho.
5. Giữ đại diện nghĩa vụ với khách; xóa nó chỉ che thiếu nguồn chứ không giải quyết lời hứa. Phải chặn bán mới, nhận diện phần nghĩa vụ bị ảnh hưởng, cấp lại hợp lệ hoặc xử lý ngoại lệ và giữ lịch sử quyết định.
6. Cần kiểm tra nguồn có thẩm quyền, phạm vi mã hàng–kho–lô–chất lượng, hiệu lực và tác động đã áp dụng. Bản tin cũ lặp không thay quyết định cách ly mới; đính chính hợp lệ có thể cập nhật đúng phạm vi nhưng không được tự lan sang mọi kho.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số dư chỉ rõ biến thể, đơn vị đo, kho, lô hoặc không áp dụng lô, chất lượng và mốc quan sát.
- [ ] Tách dòng tổng khỏi dòng thành phần; không cộng quan hệ “trong đó” như nguồn hàng độc lập.
- [ ] Lọc tập kho phục vụ, điều kiện lô và chất lượng trước khi cộng lượng cho một yêu cầu mua.
- [ ] Chứng minh giữ cha bằng tổng phần đã gán cộng phần chưa gán; không trừ cha và con hai lần.
- [ ] Ghi rõ cấp áp dụng dự phòng và phần đã bao gồm trong hạn mức để mỗi ràng buộc chỉ được trừ một lần.
- [ ] Chốt giữ hàng cuối theo một quyết định hiệu lực; gửi lại cùng ý định không tăng đơn, giữ, lượt mã hoặc thu tiền.
- [ ] Xuất đúng lượng theo chứng từ đồng thời kết thúc phần giữ tương ứng; bản phát lại không áp tác động lần hai.
- [ ] Chuyển kho phân biệt hàng đi đường; chuyển chất lượng bảo toàn vật lý và cập nhật đúng tập đủ bán.
- [ ] Cách ly lô đã giữ vẫn giữ được nghĩa vụ, cấp phát bị ảnh hưởng và phần thiếu nguồn cần xử lý.
- [ ] Nhận trả giữ nguồn đã giao và lô bắt buộc; thiếu truy vết không được tự gán lô để nhập tốt.
- [ ] Đối chiếu ca O-2103: vật lý cuối 17, khả dụng K-HN 5 và K-HCM 3 ở nhánh đạt tốt; hoàn 270.000, thu ròng 480.000.
- [ ] Kiểm quyền xem, điều chỉnh và giải cách ly riêng; bản tin muộn hoặc đính chính chỉ tác động đúng nguồn và phạm vi được phép.

## 12. Chốt bản bàn giao bằng bốn đường truy vết

Một đặc tả tồn theo mã hàng, kho, lô và chất lượng được coi là dùng được khi có thể đi qua bốn đường truy vết:

1. **Từ lời hứa mua:** dòng đơn và biến thể khách chọn → tập kho/lô/chất lượng đủ điều kiện → quyền giữ → cấp phát thực tế → chứng từ xuất.
2. **Từ số dư:** con số đang hiển thị → hạt số dư → các tác động nguồn và quyết định chất lượng → các quyền giữ còn chiếm khả dụng → chính sách dự phòng/khả năng phục vụ.
3. **Từ hàng trả:** phần lượng đã giao → quyền trả → lần nhận thực tế → lô hoặc ngoại lệ truy vết → quyết định tốt/hỏng/cách ly → ảnh hưởng khả dụng.
4. **Từ khoản tiền:** khoản thu → dòng và phân bổ đã chốt → quyền hoàn → khoản hoàn cùng kết quả, độc lập với bằng chứng hàng đã về và chất lượng đã đạt.

Cộng đúng số lượng chỉ là một nửa của công việc. Nửa còn lại là bảo đảm mỗi số lượng có cùng nghĩa với quyết định mà nó đang hỗ trợ. Một chiếc ở sai biến thể, sai kho, sai lô hoặc chưa đạt chất lượng không thể được dùng để lấp một lời hứa chỉ vì tổng toàn hệ thống vẫn dương.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra cách phân biệt tồn tại địa điểm, hàng có thể mua, đã cam kết, không khả dụng và đang về; dùng để đối chiếu nghĩa số, không áp tên trạng thái máy móc cho mô hình của bài.
2. [Microsoft Learn — Inventory transaction details](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-transactions-details): Tra các chiều hàng, địa điểm, lô và trạng thái trên giao dịch tồn; hỗ trợ kiểm tra hạt dữ liệu và khả năng truy vết chứng từ.
3. [Microsoft Learn — Inventory statuses](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-statuses): Tra tác động của trạng thái tồn tới khả năng sử dụng và xử lý hàng, phân biệt quyết định chất lượng với số lượng đang hiện diện.
4. [GS1 Web Vocabulary — hasBatchLotNumber](https://ref.gs1.org/voc/hasBatchLotNumber): Tra ý nghĩa mã lô đối với thông tin truy vết của mặt hàng; không dùng chuỗi mã lô đơn lẻ thay toàn bộ danh tính mã hàng và phạm vi quản lý.
