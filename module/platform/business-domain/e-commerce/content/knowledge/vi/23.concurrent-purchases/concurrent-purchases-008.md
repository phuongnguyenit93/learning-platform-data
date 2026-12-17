# Kiểm soát lượt ưu đãi và tồn hàng khi cùng bị tranh chấp

> **Trọng tâm bài học:** phân tích một phương án mua cần đồng thời quyền hàng, lượt ưu đãi và ngân sách, thay vì kiểm tra từng số dư riêng lẻ. **Nguyên tắc cốt lõi:** chỉ nhận đúng bản khách đã xác nhận khi mọi quyền bắt buộc còn hợp lệ; gửi lại, hết hạn và hậu mãi không được nhân đôi tác động hoặc lấy mất quyền đã cam kết.

## Mục tiêu học tập

- Phân biệt ảnh chụp khả dụng, quyền giữ tạm, quyền theo đơn và lượt ưu đãi đã sử dụng.
- Xác định phạm vi nguồn chung và tính số hàng, lượt, ngân sách còn cấp khi nhiều phương án cạnh tranh.
- Thiết kế quyết định nhận hoặc dừng phương án khi chỉ một phần quyền được cấp hoặc kết quả chưa rõ.
- Tính giá mới cần khách xác nhận và tiền hoàn từng đơn vị theo phân bổ giảm của đơn đã nhận.
- Kiểm chứng không vượt nguồn, không tạo trùng quyền và không hoàn tiền trùng qua nhật ký đầu-cuối.

## 1. Bài toán: có hàng chưa đủ, còn lượt mã cũng chưa đủ

Một khách nhìn thấy “còn 1 sản phẩm” và “mã còn sử dụng được” không có nghĩa cửa hàng đã có thể nhận đơn theo tổng tiền đang hiển thị. Hai nhận định đó có thể được tính ở hai thời điểm, trên hai nguồn dữ liệu và trước khi các khách khác xác nhận mua.

Khi hàng và ưu đãi đều khan hiếm, câu hỏi phân tích nghiệp vụ không còn là kiểm tra riêng từng số dư. Cần xác định **một lần xác nhận mua có được chấp nhận với đúng tập hàng và đúng quyền lợi khách đã đồng ý hay không**. Một phương án hợp lệ phải đồng thời có đủ căn cứ cho mọi nguồn bắt buộc của phương án đó.

Ví dụ:

- Còn một bình giữ nhiệt và một lượt mã giảm 80.000 đồng. Hai khách cùng xác nhận giỏ có bình và cùng dùng mã.
- Hàng còn đủ nhưng mã chỉ còn 50.000 đồng ngân sách, trong khi mỗi đơn cần giữ 30.000 đồng.
- Hai mã còn lượt toàn chương trình, nhưng khách đã dùng gần hết giới hạn riêng của mình.
- Một combo còn đủ thành phẩm trên màn hình nhưng sử dụng chung cấu phần với sản phẩm bán lẻ đang được người khác giữ.

Đơn không được thành công theo giá có mã nếu quyền ưu đãi chưa được bảo đảm. Cũng không được tiêu hao lượt mã vĩnh viễn cho một lần mua đã xác định không thể có hàng. Nếu khách đồng ý mua không mã hoặc mua bớt hàng, đó phải là **phương án mới được xác nhận rõ**, không phải cách âm thầm sửa bản mua cũ để làm nó có vẻ thành công.

Các số liệu, mã hàng, tên khách và chính sách trong bài là giả định học tập. Không suy thời hạn giữ, cách hoàn lượt hoặc thứ tự ưu tiên của một nhà cung cấp thành quy tắc chung cho mọi cửa hàng.

## 2. Phân biệt bốn lớp bằng chứng trước khi thiết kế luồng

### 2.1. Điều kiện đủ quyền không phải số lượt còn lại

Một ưu đãi có thể đồng thời có nhiều ràng buộc:

| Nhóm ràng buộc | Câu hỏi nghiệp vụ | Bằng chứng cần có |
| :--- | :--- | :--- |
| Điều kiện giỏ | Dòng nào đủ điều kiện, có đạt mức tiền tối thiểu không? | Phiên bản giỏ, tập dòng xét và kết quả tính |
| Điều kiện khách | Chủ thể này thuộc nhóm được hưởng và còn quyền riêng không? | Danh tính có thẩm quyền và giới hạn đã dùng/đang giữ |
| Hạn mức toàn chương trình | Toàn chương trình còn được cấp thêm quyền không? | Sổ lượt hoặc sổ ngân sách cùng phạm vi |
| Hiệu lực theo thời gian | Thời điểm nào quyết định được hưởng? | Chính sách và mốc có thẩm quyền |
| Khả năng kết hợp | Có được dùng cùng mã, giá hoặc quà khác không? | Quy tắc kết hợp đã chốt |

“Giỏ đủ điều kiện” chỉ trả lời một phần. Một giỏ đạt tối thiểu 700.000 đồng vẫn có thể không lấy được lượt cuối. Ngược lại, chương trình còn một lượt không có nghĩa mọi giỏ đều được dùng.

### 2.2. Khả dụng hàng không phải quyền sở hữu món hàng

Phân biệt ít nhất:

1. **Ảnh chụp khả dụng:** số lượng dùng để tư vấn hoặc báo giá tại một mốc.
2. **Quyền giữ tạm:** phần hàng đã bảo vệ cho một ý định mua, có phạm vi và thời hạn.
3. **Quyền theo đơn được chấp nhận:** phần hàng bảo đảm cho cam kết bán, theo chính sách thực hiện của cửa hàng.
4. **Xuất kho:** hàng vật lý đã được ghi nhận rời nguồn; không còn là một quyền giữ chờ sử dụng.

Khách có thể còn quyền hợp lệ của chính mình dù số khả dụng cho **khách mới** đã về 0. Không được kiểm tra lại số khả dụng chung rồi từ chối chủ thể đang sở hữu quyền đó. Ngược lại, một bản tồn hiển thị cũ không cho phép lấy quyền mà người khác vừa được cấp.

### 2.3. Lượt giữ ưu đãi không đồng nghĩa lượt đã sử dụng

Với mô hình giữ trước rồi tiêu dùng khi nhận đơn, sổ ưu đãi phải thể hiện được:

- Đang giữ tạm cho lần xác nhận nào.
- Đã chuyển thành sử dụng gắn với đơn nào.
- Đã giải phóng vì chưa nhận được đơn hoặc vì hết hạn.
- Đã hoàn lại theo một quyết định hậu mãi, nếu chính sách cho phép.

Chuyển từ giữ tạm sang sử dụng không được trừ thêm một lượt mới. Một lượt đã dùng không được trả lại chỉ vì thông báo “đơn hoàn tất” hoặc vì một tác vụ dọn quyền giữ cũ chạy muộn.

### 2.4. Quyết định nhận đơn khác kết quả từng thao tác con

Một hệ thống có thể đã tạo mã hồ sơ, giữ được hàng hoặc mở phiên thanh toán nhưng chưa chấp nhận đơn. Tên trạng thái như `CREATED` không đủ để kết luận cam kết bán đã hình thành.

Đặc tả phải chỉ rõ:

- Mốc nào kết luận “đơn đã được chấp nhận theo phương án này”.
- Những quyền và điều kiện nào là bắt buộc ở mốc đó.
- Nếu một phần tác động đã xảy ra nhưng kết quả nhận đơn chưa rõ, ai đối chiếu và khách được thấy thông điệp gì.
- Quyền nào còn tạm thời và quyền nào đã chuyển sang cam kết không được dọn theo hạn cũ.

Không dùng lỗi kết nối làm bằng chứng chưa có tác động. Một yêu cầu giữ lượt bị mất phản hồi có thể đã giữ thành công; gửi lại bằng mã mới có thể chiếm thêm lượt thứ hai.

## 3. Chốt chính sách tranh chấp trước khi nói tới cách triển khai

### 3.1. Đơn vị tranh chấp và phạm vi hạn mức

Mỗi nguồn cần một định nghĩa không mơ hồ:

| Nguồn | Phạm vi phải làm rõ | Đơn vị |
| :--- | :--- | :--- |
| Hàng có sẵn | Biến thể, nguồn kho hoặc bể hàng dùng chung, tình trạng bán được | Chiếc, bộ hoặc đơn vị chuẩn |
| Lượt mã toàn chương trình | Chương trình, phiên chính sách, có dùng chung các kênh không | Lượt |
| Lượt theo khách | Chủ thể, chương trình, kỳ giới hạn, các phiên liên quan | Lượt |
| Ngân sách ưu đãi | Chương trình, loại tiền, phần ngân sách được cấp | Đồng hoặc đơn vị tiền nhỏ nhất |
| Quà tặng | Mã hàng quà và nguồn thực hiện, có chung tồn bán lẻ không | Đơn vị quà |
| Giới hạn mua | Chủ thể, sản phẩm/nhóm, kỳ và quy tắc hoàn hạn mức | Số lượng |

Nếu hai kênh cùng bán một chiếc bình thì không được coi mỗi kênh có một chiếc độc lập chỉ vì có hai mã kho ảo. Nếu hai mã khuyến mãi chia sẻ một ngân sách, hai sổ mã riêng không được cùng chi hết toàn bộ quỹ chung.

### 3.2. Trọn phương án hay chấp nhận một phần

Có ba chính sách thường gặp, không được trộn ngầm trong cùng luồng:

- **Trọn phương án:** chỉ nhận khi đủ mọi hàng và mọi quyền ưu đãi của bản xác nhận. Thiếu một nguồn bắt buộc thì không nhận bản đó.
- **Đề nghị phương án thay thế:** giữ được phần nào chưa có nghĩa đã bán phần đó. Hệ thống báo phần thiếu, tính lại giá/quyền và yêu cầu khách xác nhận.
- **Chấp nhận từng nhóm độc lập:** chỉ dùng khi khách đã được biết rõ phạm vi nhóm, tổng tiền và tác động ưu đãi; từng nhóm có căn cứ chấp nhận riêng.

Ví dụ mã giảm 80.000 đồng yêu cầu tiền hàng trước giảm ít nhất 700.000 đồng. Giỏ hai áo 600.000 đồng và một bình 200.000 đồng đạt điều kiện. Nếu bình hết, hai áo còn 600.000 đồng không đạt. Không được vừa bỏ bình, vừa giữ nguyên mức giảm 80.000 của phương án cũ. Phương án hai áo không mã có thể hợp lệ, nhưng phải được chốt như một sự đồng ý mới.

### 3.3. Ưu tiên phân xử khác an toàn nguồn

Quy tắc ưu tiên có thể dựa trên thứ tự tiếp nhận hợp lệ, một hàng đợi có thẩm quyền hoặc chính sách phân bổ đã công bố. Cần ghi rõ thời điểm, nguồn thứ tự và cách xử lý bằng nhau.

Tuy nhiên, “ưu tiên người đến trước” không tự bảo vệ được số dư. Dù chọn ai trước, tổng quyền hợp lệ vẫn không được vượt nguồn. Một màn hình ghi thời điểm bấm sớm hơn không có quyền ghi đè một quyết định cấp nguồn đã hợp lệ tại nơi có thẩm quyền.

Với nhiều nguồn, cần trả lời thêm: ưu tiên được áp dụng cho cả phương án hay riêng từng tài nguyên? Nếu hàng ưu tiên An nhưng mã ưu tiên Bình, có thể xuất hiện hai phương án đều thiếu một nửa. Đó là trạng thái phải có đường kết thúc, không phải lý do tự cấp thêm hàng hoặc lượt mã.

## 4. Mô hình quyền ghép và các bất biến cần giữ

### 4.1. Một lần xác nhận, nhiều thành phần quyền

Có thể biểu diễn một phương án mua bằng tập yêu cầu:

```text
Lần xác nhận PI-A, phiên bản 1
  Hàng: AO-XANH-M × 2 từ nguồn bán hợp lệ
  Hàng: BINH-500 × 1 từ nguồn bán hợp lệ
  Ưu đãi: LAST80 × 1 lượt toàn chương trình
  Ưu đãi: LAST80 × 1 lượt theo khách An
  Điều kiện: tiền hàng trước giảm >= 700.000 đồng
  Tổng khách xác nhận: 750.000 đồng gồm phí giao 30.000 đồng
```

Đây là **một phương án nghiệp vụ**, không phải một dòng hàng mới cho mỗi quyền. Lượt toàn chương trình và lượt theo khách là hai thành phần kiểm soát của cùng một lần sử dụng mã, không phải hai lần giảm 80.000 đồng.

Mỗi thành phần cần biết nguồn, lượng, chủ thể hưởng, phiên chính sách, trạng thái và quan hệ với quyết định nhận đơn. Không chỉ lưu một cờ chung `reserved = true`.

### 4.2. Bất biến hàng trong một nguồn được xác định

Trong ca dùng tồn vật lý có sẵn, đặt:

- `E`: hàng vật lý đủ điều kiện bán trong phạm vi.
- `R`: tổng lượng đang bị chiếm bởi mọi quyền còn hiệu lực, gồm tạm thời và theo đơn nhưng không đếm chồng.
- `B`: phần dự phòng không dành bán, không trùng với `R`.
- `A`: lượng còn cấp cho yêu cầu mới.

```text
A = max(0, E - R - B)
R + B <= E, trừ khi một sai lệch có thật được mở thành ngoại lệ
```

Nếu xuất một chiếc, `E` giảm một và phần quyền chờ xuất tương ứng giảm một. Không trừ chiếc đó ở cả xuất lẫn giữ cũ. Nếu phát hiện mất hàng sau khi đã cam kết, không sửa bất biến bằng cách xóa quyền khách; phải mở thiếu bảo đảm và xử lý theo chính sách.

Công thức trên không dùng nguyên xi cho đặt trước hoặc nợ hàng. Các mô hình đó cần nguồn tương lai và trần cam kết riêng.

### 4.3. Bất biến lượt ưu đãi

Với chương trình có hạn mức cố định `L`, gọi `U` là lượt sử dụng đang có hiệu lực và `H` là lượt tạm giữ còn hiệu lực:

```text
Lượt còn cấp = L - U - H
U + H <= L
```

Chuyển một quyền tạm sang sử dụng:

```text
H giảm 1
U tăng 1
Lượt còn cấp không đổi
```

Giải phóng quyền tạm của lần mua đã bị từ chối:

```text
H giảm 1
U không đổi
Lượt còn cấp tăng 1
```

Hoàn lại lượt **đã dùng** là tác động riêng, chỉ xảy ra nếu đúng quyết định và chính sách cho phép. Không ghi giảm `U` đơn giản vì nhận yêu cầu trả một phần.

### 4.4. Bất biến ngân sách tiền và giới hạn theo khách

Nếu chương trình còn chịu ngân sách tiền:

```text
Giảm giá đã ghi nhận còn hiệu lực + giảm giá đang giữ <= ngân sách được cấp
```

Phải giữ **số tiền theo kết quả tính của phương án**, không chỉ giữ một lượt. Chương trình còn hai lượt nhưng chỉ còn ngân sách 50.000 đồng không thể chấp nhận đồng thời hai mức giảm 30.000 đồng.

Tương tự, kiểm tra theo khách phải cộng quyền đang giữ ở mọi phiên thuộc cùng chủ thể. Hai tab không tạo ra hai hạn mức khách hàng độc lập. Cần có luồng xác minh danh tính và xử lý chưa xác định chủ thể; không dùng địa chỉ IP như bằng chứng tuyệt đối hai người là một.

### 4.5. Bất biến chấp nhận phương án

Một quyết định chấp nhận chỉ hợp lệ khi tại điểm chốt:

1. Phiên bản hàng, giá, phí và ưu đãi đúng với bản khách đã xác nhận.
2. Từng nguồn bắt buộc có quyền còn hiệu lực hoặc căn cứ cam kết tương đương theo mô hình.
3. Không dùng cùng một quyền cho hai đơn hoặc hai lần sử dụng độc lập.
4. Quyền đã chuyển sang đơn không còn bị tác vụ hết hạn tạm thời lấy lại.
5. Số tiền đáp ứng điều kiện thanh toán của mô hình; không suy “đã mở phiên trả tiền” thành “đã thu”.

Đây là yêu cầu kết quả, không bắt buộc mọi hệ thống phải dùng một giao dịch cơ sở dữ liệu chung. Đội giải pháp chọn cách thực hiện, nhưng không được làm mất các bảo đảm nghiệp vụ.

## 5. Thiết kế luồng khi các nguồn có thể không cùng thành công

### 5.1. Trình tự tham chiếu

Một luồng phân tích có thể diễn tả:

```mermaid
flowchart TD
    A["Xác minh lần xác nhận và phiên bản"] --> B{"Lần xác nhận thuộc trường hợp nào?"}
    B -->|Đã có kết quả| C["Trả kết quả gốc; không cấp lại quyền"]
    B -->|Cùng mã nhưng khác bản| D["Báo xung đột; cần xác nhận bản mới"]
    B -->|Mới hợp lệ| E["Tính điều kiện và nhu cầu từng nguồn"]
    E --> F["Xin quyền bắt buộc; ghi từng kết quả"]
    F --> G{"Có kết quả chưa rõ?"}
    G -->|Có| H["Đối chiếu cùng định danh trong hạn xử lý"]
    H --> I{"Đã có đủ bằng chứng?"}
    I -->|Chưa| J["Đang xác minh; giao người xử lý; chưa nhận đơn"]
    I -->|Có| K{"Đủ quyền và điều kiện tại điểm chốt?"}
    G -->|Không| K
    K -->|Có| L["Chấp nhận đúng bản; chuyển quyền sang đơn"]
    K -->|Không| M["Dừng bản cũ; có thể báo giá bản mới"]
    M --> N["Giải phóng đúng quyền tạm còn thuộc bản dừng"]
    N --> O["Đối soát và giải quyết khoản thu thực tế"]
```

Không yêu cầu khách chờ vô thời hạn. Nếu chưa kết luận được, phản hồi “đang xác minh kết quả của lần xác nhận này” kèm mã theo dõi và đường tra cứu an toàn. Không hiển thị đơn thành công chỉ vì một trong các quyền con đã cấp.

### 5.2. Thứ tự xin nguồn và giới hạn thời gian

Một thứ tự ổn định, hoặc cơ chế bảo vệ theo cả phương án, có thể giảm tình huống mỗi người giữ một nửa. Nhưng đặc tả nghiệp vụ cần tập trung vào điều kiểm chứng được:

- Không giữ một nguồn hiếm vô hạn trong khi nguồn còn lại chắc chắn không cấp được.
- Nếu cho phép chờ, phải có hạn, người chịu trách nhiệm và kết quả khi hết chờ.
- Không giữ hàng một lần nữa chỉ vì đang thử lại quyền mã.
- Không tạo lần xác nhận mới để che kết quả chưa rõ của lần cũ.
- Không giật một quyền hợp lệ của khách khác chỉ để làm đủ bộ cho khách ưu tiên.

Có thể có nhiều **lần thử xử lý nội bộ** cho một lần xác nhận nghiệp vụ. Mỗi lần thử cần truy vết, còn kết quả kinh doanh vẫn phải chống tạo trùng theo ý định mua và phiên bản. Tự đổi mã nội bộ không cho phép nhân đôi tổng quyền.

### 5.3. Khi An giữ hàng, Bình giữ mã

Giả sử trong khoảng phối hợp, An có quyền bình còn Bình có quyền mã, nhưng cả hai yêu cầu đều bắt buộc cả hai nguồn:

- Không người nào được báo đã chấp nhận đủ phương án.
- Các quyền tạm vẫn được tính chiếm nguồn trong lúc còn hiệu lực; không giả vờ đã giải phóng.
- Bộ điều phối áp dụng chính sách đã chốt: chờ hữu hạn hoặc dừng và giải phóng phần của đúng phương án.
- Chỉ sau khi có bằng chứng nguồn đã trở lại mới được cấp cho người tiếp theo.
- Nếu chọn thử lại cho An, lần thử đó phải kiểm tra lại quyền và phiên bản, không khôi phục bằng cách ghi đè chủ sở hữu Bình.

Cần nghiệm thu cả trường hợp giải phóng bị mất phản hồi. Cấp một lượt mới trước khi biết lượt cũ đã nhả có thể làm chương trình vượt trần; nhả lại bằng một lệnh độc lập thiếu kiểm soát có thể trả cùng lượt hai lần.

## 6. Ma trận quyết định cho bốn kết quả ghép

Bảng sau giả định chính sách trọn phương án và mọi quyền được nhắc tới còn tạm thời, chưa có quyết định chấp nhận:

| Quyền hàng | Quyền ưu đãi | Kết quả phương án | Tác động bắt buộc |
| :--- | :--- | :--- | :--- |
| Đủ | Đủ | Có thể chấp nhận nếu các điều kiện khác đạt | Chốt đúng phiên bản; chuyển quyền, không cấp thêm |
| Đủ | Không đủ | Không nhận theo giá có mã | Dừng hoặc đề nghị không mã; giải phóng hàng theo chính sách đã xác định |
| Không đủ | Đủ | Không nhận bản trọn giỏ | Giải phóng lượt tạm; đề nghị thay hàng/mua bớt phải tính lại |
| Không đủ | Không đủ | Không nhận | Không phát sinh cam kết hàng hay quyền ưu đãi mới |
| Chưa rõ | Bất kỳ | Chưa được kết luận không có quyền hàng | Tra cứu theo định danh gốc; không cấp thêm độc lập |
| Bất kỳ | Chưa rõ | Chưa được kết luận chưa chiếm mã | Đối chiếu quyền ưu đãi và chặn nhân đôi tác động |

Nếu đã có đơn được chấp nhận, không áp dụng lại bảng như thể đang đặt mới. Khi đó phải bảo vệ cam kết hiện có; thiếu bằng chứng hoặc sai lệch nguồn là hồ sơ đối soát, không phải quyền tự xóa đơn hay tự thu lại giá mới.

### 6.1. Bị mất mã nhưng hàng vẫn còn

Thông điệp đúng nên chỉ rõ: bản có mã chưa được nhận; có thể mua không mã với tổng mới hoặc dừng. Nút xác nhận mới phải gắn với phiên bản tổng mới. Khách bấm “thử lại” trên bản cũ không được mặc nhiên xem là chấp nhận trả thêm.

### 6.2. Còn mã nhưng thiếu một dòng hàng

Không trả lời đơn giản “mã thành công”. Hệ thống cần kiểm tra lại điều kiện trên phần được đề nghị mua. Nếu giảm số lượng làm mất ngưỡng, ưu đãi bị gỡ khỏi **phương án chưa chấp nhận**; nếu đơn cũ đã chấp nhận rồi mới hủy, áp dụng chính sách hủy/thu hồi quyền lợi của đơn đó, không giả vờ báo giá cũ chưa từng tồn tại.

## 7. Ví dụ hoàn chỉnh: hai khách tranh một bình và một lượt LAST80

### 7.1. Dữ kiện và chính sách ca chính

Tại kho `K1`, trong phạm vi bán trực tuyến:

| Nguồn | Số ban đầu | Ghi chú |
| :--- | ---: | :--- |
| `AO-XANH-M` đạt chất lượng | 4 chiếc | Chưa có giữ trước, không có dự phòng |
| `BINH-500` đạt chất lượng | 1 chiếc | Không có hàng dự kiến hoặc nguồn thay |
| Lượt toàn chương trình `LAST80` | 1 lượt | Chưa sử dụng và chưa tạm giữ |
| Lượt riêng của An/Bình | Mỗi người còn 1 | Cùng kiểm soát với trần toàn chương trình |

Giá một áo 300.000 đồng, một bình 200.000 đồng. LAST80 giảm cố định 80.000 đồng nếu tiền hàng trước giảm ít nhất 700.000 đồng. Không có giảm khác. Phí giao 30.000 đồng mỗi đơn, không nhân theo số kiện. Các số tiền là đồng Việt Nam; trong ca không cộng thêm thuế hoặc khoản phí nào ngoài số đã nêu.

An và Bình mỗi người xác nhận hai áo và một bình. Tiền hàng trước giảm là:

```text
2 × 300.000 + 200.000 = 800.000 đồng
Giảm LAST80 = 80.000 đồng
Tiền hàng sau giảm = 720.000 đồng
Tổng phải trả = 720.000 + 30.000 = 750.000 đồng
```

Chính sách của ca:

- Trọn phương án: chỉ nhận giỏ có đủ cả hàng và LAST80; không tự bỏ mã hoặc bỏ bình.
- Cấp quyền có thẩm quyền và phối hợp trong thời hạn hữu hạn; ở ca chính An được cấp đủ trước.
- Khi chấp nhận, quyền hàng chuyển sang đơn; LAST80 chuyển từ tạm giữ sang đã sử dụng, không trừ thêm.
- Mô hình ca yêu cầu thu đủ 750.000 đồng trước khi chấp nhận; khoản thu và quyền hàng phải được đối chiếu đúng lần mua.
- Tách giao không tăng phí khách.
- Sau khi nhận đơn, trả một phần giữ phân bổ giảm gốc; không thu hồi ưu đãi phần giữ và không hoàn phí giao.
- Trả một áo không hoàn lại lượt LAST80. Hàng trả chỉ bán lại sau khi kiểm tra đạt.

### 7.2. Phân bổ giảm xuống phần hàng có thể trả

Phân bổ theo tỷ lệ giá trước giảm:

| Dòng | Giá trước giảm | Giảm phân bổ | Tiền hàng thực trả | Theo một đơn vị |
| :--- | ---: | ---: | ---: | ---: |
| L1: hai áo | 600.000 | 60.000 | 540.000 | 270.000 mỗi áo |
| L2: một bình | 200.000 | 20.000 | 180.000 | 180.000 một bình |
| Tổng hàng | 800.000 | 80.000 | 720.000 | Không có phần dư |

Lượt mã là một, dù giảm được phân bổ về hai dòng. Không tạo “hai lượt mã” từ hai bản ghi phân bổ. Khi trả một áo, giá trị hàng hoàn là 270.000 đồng, không phải 300.000 đồng.

### 7.3. Nhật ký từ tranh chấp đến chấp nhận

| Mốc | Bằng chứng/quyết định | Hàng còn cấp cho người mới: áo/bình | LAST80: tạm giữ/đã dùng/còn cấp |
| :--- | :--- | :--- | :--- |
| T0 | Chưa có quyền | 4/1 | 0/0/1 |
| T1 | An được giữ `HS-A`: áo 2, bình 1 | 2/0 | 0/0/1 |
| T2 | An được giữ `HP-A`: LAST80 một lượt | 2/0 | 1/0/0 |
| T3 | Bình được kiểm tra theo lần xác nhận riêng; không có quyền bình và mã cho phương án | 2/0 | 1/0/0 |
| T4 | Khoản thu `PAY-A` 750.000 thành công, liên kết đúng PI-A/v1; cả hai quyền còn hiệu lực | 2/0 | 1/0/0 |
| T5 | Chấp nhận `O-A`; chuyển quyền hàng sang đơn, HP-A thành sử dụng LAST80 | 2/0 | 0/1/0 |
| T6 | Phản hồi cho An mất; An gửi lại PI-A/v1 | 2/0 | 0/1/0 |

T6 phải trả lại kết quả gắn với O-A, không thêm đơn, không thêm quyền giữ và không thêm lần dùng mã. Có thể kèm tình trạng hiện tại đã tra cứu, nhưng không thay kết quả gốc bằng một yêu cầu đặt mới.

T3 không được giữ hai áo vô hạn cho Bình khi phương án chắc chắn thiếu bình và mã. Nếu đã có quyền áo tạm được cấp ở một bước nội bộ trước đó, phải đưa quyền đó vào luồng giải phóng có bằng chứng. Bảng ca chính dùng nhánh Bình không được cấp quyền thành phần nào nên không cộng thêm một lần nhả giả.

### 7.4. Tiền đến muộn của người không được nhận đơn

Giả sử hệ thống đối soát phát hiện `PAY-B` đã thu thật 750.000 đồng cho bản PI-B/v1 dù bản đó không được chấp nhận. Đây là ngoại lệ tiền, không phải căn cứ lấy bình từ An.

Cần có một nghĩa vụ hoàn `OB-B` 750.000 đồng gắn đúng khoản thu và lý do không nhận đơn. Khi hoàn đang chờ, vẫn thể hiện nghĩa vụ còn phải trả và hạn mức đang xử lý. Gửi lặp thông báo PAY-B hoặc kết quả hoàn không được tạo nghĩa vụ mới hoặc hoàn thêm.

Sau khi hoàn đủ thành công:

```text
Bình: đã thu 750.000 - đã hoàn 750.000 = thu ròng 0
Không có đơn bán được chấp nhận cho PI-B/v1
Không có lượt LAST80 đã dùng của Bình
Không có quyền hàng của Bình trên bình đang thuộc O-A
```

Nếu chưa có khoản thu thành công mà chỉ có quyền thu chưa sử dụng, phải xử lý quyền thu theo luồng tương ứng, không ghi một khoản hoàn tiền chưa từng thu.

### 7.5. Giao tách và trả một phần của An

O-A giao hai lần: F1 gồm một áo và bình, F2 gồm một áo. Tổng đã xuất là áo 2, bình 1. Không tạo thêm một phí giao 30.000 ở F2.

Sau xuất:

- Vật lý áo còn 2, bình còn 0.
- Quyền hàng chờ xuất của O-A bằng 0.
- Khả dụng cho khách mới là áo 2, bình 0.
- LAST80 đã dùng 1, còn cấp 0.

An trả áo nhận ở F2; hàng về kiểm tra đạt và được đưa lại nguồn bán. Khoản hoàn `RF-A` thành công 270.000 đồng theo phân bổ gốc.

| Chỉ tiêu cuối | Kết quả |
| :--- | ---: |
| Áo đặt/giao lịch sử | 2/2 |
| Áo nhận trả đạt | 1 |
| Áo An còn giữ | 1 |
| Bình An còn giữ | 1 |
| Vật lý và khả dụng áo tại K1 | 3 |
| Vật lý và khả dụng bình | 0 |
| Tổng thu của An | 750.000 |
| Tổng hoàn của An | 270.000 |
| Thu ròng của An | 480.000 |
| Giá trị hàng An giữ | 270.000 + 180.000 = 450.000 |
| Phí không hoàn | 30.000 |
| LAST80 đã dùng/còn cấp | 1/0 |

Đối chiếu 450.000 tiền hàng giữ cộng 30.000 phí bằng thu ròng 480.000 đồng. Việc áo quay lại tồn không tạo lại một lượt mã; đó là hai chính sách và hai loại sổ khác nhau.

### 7.6. Những lựa chọn thiết kế cần bàn giao

1. **Gắn quyền với PI/v1 và tập nhu cầu:** để phản hồi mất hoặc lần truyền trùng không xin lại cùng một bình, cùng một lượt mã.
2. **Lưu giảm phân bổ khi nhận đơn:** để trả áo theo 270.000 đồng dù mã hiện tại hết lượt hoặc chương trình đã kết thúc.
3. **Chuyển quyền thay vì trừ thêm:** giữ nguồn đang chiếm đúng một lần khi bước từ chờ sang đơn đã nhận.
4. **Tách không nhận đơn và giải quyết tiền:** để tiền muộn không cướp hàng của người thắng, nhưng khoản thu thật vẫn được hoàn và đối soát.
5. **Tách trả hàng và trả lượt:** để kho không điều khiển chính sách mã, và trạng thái hoàn tiền không tự mở lại quyền mua ưu đãi.

Bộ bàn giao nên có sơ đồ trạng thái, ma trận bốn kết quả ghép, hợp đồng từng quyền, bảng phân bổ, nhật ký ca và các ca kiểm chứng cuối bài. Một ảnh chụp “đơn thành công” không chứng minh từng sổ đã đúng.

## 8. Các nhánh cạnh tranh phải đặc tả riêng

### 8.1. Có hàng nhưng mất lượt cuối

An giữ được bình trong khi một phương án hợp lệ khác đã tiêu dùng lượt LAST80. Không nhận An theo 750.000 đồng bằng cách cho số lượt âm. Hệ thống có thể đưa ra bản không mã với tiền hàng 800.000 và phí 30.000, tổng 830.000 đồng. Chỉ khi An xác nhận rõ bản này và nguồn hàng còn được bảo vệ mới chấp nhận. Nếu An dừng, nhả quyền hàng đúng phạm vi; không nhả lượt đã thuộc đơn khác.

### 8.2. Có lượt nhưng mất bình cuối

Nếu đã giữ LAST80 cho An nhưng bình không còn, không biến lượt tạm thành đã dùng. Phải nhả lượt theo đúng quyết định dừng hoặc khi không còn cần quyền đó. Đề nghị hai áo trị giá 600.000 không đạt ngưỡng mã; tổng không mã với phí là 630.000 đồng, không phải 550.000 đồng. Cần xác nhận lại giá và phạm vi mua.

### 8.3. Ngân sách đủ lượt nhưng không đủ tiền

Chương trình giảm 10%, tối đa 40.000 đồng mỗi đơn; còn hai lượt nhưng ngân sách 50.000 đồng. Hai phương án mỗi phương án được tính giảm 30.000. Tổng 60.000 vượt ngân sách. Việc trần lượt chưa hết không cho phép nhận cả hai ở mức giảm đó.

Đặc tả phải nêu chính sách khi ngân sách còn 20.000: từ chối ưu đãi hoặc đề nghị mức mới nếu chương trình cho phép và khách xác nhận. Không tự lấy mức còn dư rồi báo như đã áp dụng nguyên quy tắc 10%.

### 8.4. Hết hạn cũ chạy sau khi đã nhận đơn

Nếu An đã chuyển HS-A và HP-A sang O-A hợp lệ, một công việc dọn mang phiên quyền tạm cũ không được nhả chúng. Quyết định dọn cần đối chiếu trạng thái, phiên bản và lượng quyền còn tạm tại nguồn có thẩm quyền. Không chỉ dựa vào việc đồng hồ hiện tại đã qua hạn cũ.

### 8.5. Hủy và người mới mua lại

Khi một đơn hủy trước xuất, hàng có thể được nhả và cấp cho khách mới. Lượt mã có được trả hay không phụ thuộc chính sách ca; nếu có, cần một tác động trả lượt riêng có căn cứ hủy, không lặp.

Điều quan trọng không phải “chỉ được có một đơn trong mọi lịch sử”. Sau khi quyền cũ chấm dứt hợp lệ, một đơn mới có thể dùng cùng chiếc hàng. Bất biến là **không có hai cam kết/quyền chồng lấn trên cùng nguồn khi nguồn chỉ có một**, không phải xóa lịch sử đơn đã hủy.

## 9. Dữ liệu và hợp đồng đầu ra cho đội sản phẩm

### 9.1. Hồ sơ tối thiểu

| Hồ sơ | Những thông tin phải xác định |
| :--- | :--- |
| Lần xác nhận mua | Chủ thể, định danh nghiệp vụ, phiên bản phương án, dữ kiện bất biến, trạng thái kết quả |
| Nhu cầu hàng | Dòng, số lượng, nhóm phụ thuộc, nguồn hoặc phạm vi nguồn đủ điều kiện |
| Quyền hàng | Định danh, chủ sở hữu, nguồn, lượng được cấp/đang giữ/đã dùng/đã nhả, phiên và hiệu lực |
| Kết quả tính ưu đãi | Phiên chính sách, điều kiện, tập dòng, mức giảm, phân bổ, phí và tổng |
| Quyền ưu đãi | Chương trình, phạm vi toàn cục/khách/ngân sách, lượng hoặc tiền, chủ thể hưởng, liên kết sử dụng |
| Quyết định phương án | Chấp nhận/từ chối/đang xác minh, căn cứ quyền, phiên bản được quyết định, lý do |
| Nghĩa vụ bù | Nguồn tác động cần bù, lượng/tiền, người chịu trách nhiệm, trạng thái và các lần thử |
| Dấu vết tiếp nhận | Định danh thông báo, giao dịch nguồn, lần thử và kết quả đã áp dụng |

Một quyền đã nhả vẫn cần lịch sử để nhận ra lệnh nhả gửi lại. Thời hạn lưu phản hồi nhanh không mặc nhiên là thời hạn được quên toàn bộ tác động kinh doanh.

### 9.2. Phản hồi cần trả lời được điều gì

Người mua cần biết:

- Bản nào đã được chấp nhận và tổng tiền nào có hiệu lực.
- Bản nào chưa được nhận vì thiếu hàng, thiếu ưu đãi hoặc chưa xác minh.
- Nếu có đề nghị mới, hàng/giảm/phí thay đổi ra sao và cần xác nhận gì.
- Tiền đã thu thật hay mới đang xử lý; nghĩa vụ hoàn đang ở bước nào.

Vận hành cần nhìn thêm từng nguồn còn bị chiếm, căn cứ dừng/nhận và công việc đối soát. Không đưa thông tin cá nhân hay giỏ hàng của người thắng cho người bị từ chối. Có thể báo “nguồn đã hết” mà không tiết lộ khách khác là ai.

### 9.3. Sổ theo nguồn, không chỉ theo đơn

Báo cáo kiểm soát nên đi hai hướng:

- Từ một lần mua: đã xin quyền gì, quyền nào giữ/dùng/nhả, cam kết nào được nhận, tiền nào cần giải quyết.
- Từ một nguồn hiếm: tổng đã cấp cho ai, còn hiệu lực bao nhiêu, đã dùng bao nhiêu, lượt giải phóng dựa vào quyết định nào.

Nếu tổng ở đầu đơn là 750.000 đúng nhưng sổ LAST80 bị trừ hai lượt, bài toán vẫn sai. Nếu có đúng một đơn nhưng hai quyền bình còn hiệu lực, hệ thống vẫn có rủi ro nhận thêm cam kết không đủ hàng hoặc làm nghẽn bán hàng.

## 10. Bộ tiêu chí nghiệm thu theo tác động nghiệp vụ

1. **Hai khách, hai nguồn cuối:** cho trước một bình và một lượt mã, khi hai bản trọn phương án được xử lý cạnh tranh, chỉ bản có đủ quyền hợp lệ được chấp nhận; không sổ nào vượt trần.
2. **Giữ hàng không giữ được mã:** bản có mã không được nhận; phần quyền hàng còn thuộc bản bị dừng được giải phóng có căn cứ.
3. **Giữ mã không giữ được hàng:** không chuyển lượt sang đã dùng; giải phóng đúng lượt tạm và không cộng lại lần hai khi nhận lệnh lặp.
4. **Quyền chia đôi:** không báo cả hai bản thành công; có đường chờ hữu hạn hoặc dừng, và nguồn không bị chiếm vô hạn.
5. **Phản hồi giữ mã bị mất:** gửi lại cùng yêu cầu tra cứu/phát lại cùng quyền, không giữ thêm một lượt.
6. **Cùng định danh, giỏ đổi:** trả xung đột hoặc yêu cầu xác nhận bản mới theo hợp đồng; không sửa ngầm cam kết gốc.
7. **Chấp nhận sau đủ quyền:** chuyển quyền giữ sang sử dụng không trừ nguồn lần hai.
8. **Dọn cũ sau chấp nhận:** lệnh hết hạn của phiên quyền cũ không nhả hàng/lượt đã chuyển hợp lệ sang đơn.
9. **Tiền muộn ở bản thua:** bảo vệ quyền người thắng; ghi nhận và giải quyết đúng khoản thu của bản không nhận.
10. **Thông báo tiền trùng:** số thu, nghĩa vụ hoàn và số hoàn thực tế không tăng chỉ vì nhận nhiều bản tin.
11. **Mua bớt làm mất ngưỡng:** bản đề nghị tính lại ưu đãi đúng, hiển thị tổng mới và đòi hỏi sự đồng ý phù hợp trước nhận.
12. **Ngân sách tiền cuối:** cùng còn lượt nhưng tổng giảm đã dùng và đang giữ không vượt quỹ được cấp.
13. **Hai tab cùng khách:** hạn mức theo chủ thể được kiểm soát xuyên phiên, không coi mỗi tab là một người hưởng độc lập.
14. **Trả một phần:** tiền hoàn lấy phân bổ gốc; hàng trả và lượt mã được phục hồi theo hai chính sách riêng.
15. **Giải phóng mất phản hồi:** giữ trạng thái chưa rõ có người xử lý; không cấp nguồn mới dựa vào suy đoán đã nhả.
16. **Đối chiếu cuối:** từ từng số tổng phải truy được chứng từ quyền, giảm phân bổ, khoản thu và khoản hoàn; không dùng số đúng ở đầu đơn để che sổ con sai.

Mỗi tiêu chí cần dữ kiện đầu vào, chuỗi tác động, kết quả theo từng sổ và bằng chứng quan sát. Không nghiệm thu bằng cách chỉ so đếm số bản ghi đơn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách điều chỉnh |
| :--- | :--- | :--- |
| Đọc tồn và lượt rồi mới tạo đơn, không bảo vệ quyền | Hai yêu cầu đều dùng cùng ảnh chụp và cùng được nhận | Xác định cửa cấp quyền/chốt có thẩm quyền và bất biến nguồn |
| Nhận đủ hàng là báo thành công dù mã chưa chắc chắn | Cửa hàng thiếu căn cứ cho giá đã hứa | Chấp nhận theo cả phương án bắt buộc, không chỉ theo tồn |
| Trừ lượt vĩnh viễn ngay khi người mua gõ mã | Giỏ bỏ dở chiếm hết chương trình | Phân biệt đủ điều kiện, giữ tạm và sử dụng theo chính sách |
| Giữ hàng và giữ mã rồi trừ lại lúc nhận đơn | Nhân đôi chiếm nguồn | Đặc tả chuyển trạng thái cùng quyền, không tạo tiêu dùng mới |
| Xem mất phản hồi là chưa giữ được | Thử lại bằng mã mới tạo hai quyền | Tra cứu theo định danh gốc và khóa tác động kinh doanh |
| Tự bỏ mã khi lượt cuối bị người khác lấy | Khách bị thu nhiều hơn số đã đồng ý | Đưa bản đề nghị mới và xác nhận lại |
| Giữ mã cho giỏ đầy đủ rồi bán phần còn hàng với cùng mã | Có thể vi phạm ngưỡng và trả sai giá | Tính lại trên phương án mới trước chấp nhận |
| Hoàn một áo là trả lại cả lượt mã | Mã được dùng nhiều lần hơn chính sách | Quyết định trả lượt riêng và bảo vệ chống thực hiện lặp |
| Nhả quyền chỉ theo hạn ban đầu | Tác vụ dọn lấy lại quyền đã chuyển sang đơn | Kiểm tra trạng thái, phiên và phần quyền còn tạm |
| Mỗi kênh có riêng một con số “lượt cuối” của quỹ chung | Vượt lượt hoặc vượt tiền toàn chương trình | Định nghĩa phạm vi nguồn dùng chung và sổ tổng có thẩm quyền |
| Đếm phân bổ giảm về dòng thành số lượt sử dụng | Một mã giảm trên ba dòng thành ba lượt | Tách một lần sử dụng khỏi nhiều dòng phân bổ |
| Chỉ kiểm số đơn thành công | Bỏ lọt giữ thừa, trừ mã thừa, thu hoặc hoàn trùng | Kiểm từng tác động và đối chiếu cả hai hướng |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ca chính. Không cộng tiền, lượng hoặc lượt giữa các bài.

### Bài 1. Hai bảng cuối đều đúng nhưng cam kết sai ở đâu?

Một áo cuối giá 400.000 đồng. Mã M40 giảm 40.000 cho đơn áo, còn một lượt, không có phí. An và Bình đều xác nhận mua áo có mã. Nhật ký cho thấy An giữ áo, Bình giữ lượt M40; chưa có quyết định chấp nhận và chưa thu tiền. Cả hai màn hình đều báo “đang giữ cho bạn”. Chính sách yêu cầu trọn phương án, không cho chuyển quyền của người khác.

Yêu cầu:

- Xác định có ai được báo đơn thành công chưa.
- Nêu lượng/lượt đang chiếm và phần được cấp mới.
- Viết cách kết thúc chờ mà không tự tạo thêm nguồn.
- Nếu đề nghị An mua không mã, cần điều kiện gì?

<details>
<summary>Tự đối chiếu bài 1</summary>

Chưa ai đủ cả hai nguồn, nên chưa có đơn thành công theo bản đã xác nhận. Áo đang bị An giữ một, còn cấp mới bằng 0; M40 đang bị Bình giữ một, còn cấp mới bằng 0. Đây không phải hai phương án đều không chiếm gì.

Cần áp dụng hạn phối hợp và chính sách dừng/chờ đã công bố. Khi một bản bị dừng, giải phóng đúng quyền của bản đó, xác nhận kết quả nguồn rồi mới cấp lại. Không lấy lượt của Bình chuyển cho An bằng một cập nhật tùy tiện. Nếu kết quả nhả chưa rõ, giữ hồ sơ đối soát và không dựa vào giả định đã nhả để cấp thêm.

Bản không mã của An có tổng 400.000, khác bản 360.000. Cần sự xác nhận phù hợp của An, phiên bản mới và quyền áo còn hợp lệ ở điểm nhận. Việc An từng muốn mua với mã không đủ để thu thêm 40.000.

</details>

### Bài 2. Còn hai lượt nhưng ngân sách chỉ còn 70.000 đồng

Chương trình P giảm cố định 40.000 đồng trên mỗi đơn đủ điều kiện. Hạn mức còn cấp theo lượt là hai; ngân sách còn 70.000 đồng, chưa có giữ khác. Hai đơn A/B đều đủ điều kiện giỏ và còn đủ hàng; mỗi đơn cần mức giảm 40.000. Chính sách không cho giảm một phần mức ưu đãi.

Yêu cầu:

- Có thể nhận cả hai theo giá có P không?
- Nếu A được cấp quyền trước, lập số lượt và tiền đang giữ/còn cấp.
- Nếu A bị dừng trước nhận đơn, phải khôi phục những gì và bằng căn cứ nào?
- Nếu kết quả giải phóng tiền chưa rõ nhưng lượt đã có bằng chứng nhả, B có thể được chấp nhận ngay không?

<details>
<summary>Tự đối chiếu bài 2</summary>

Không thể nhận cả hai: cần 80.000 nhưng chỉ có 70.000. Sau khi A được giữ, còn một lượt về mặt đếm, ngân sách khả dụng còn 30.000; số đang giữ là một lượt và 40.000 đồng. B không lấy được mức giảm trọn 40.000 dù hàng còn đủ và lượt còn một.

A dừng trước nhận thì có quyết định giải phóng quyền lượt và quyền ngân sách gắn A; nếu từng giữ hàng bắt buộc thì giải phóng cả quyền hàng theo đúng nguồn. Mỗi tác động phải chống lặp, không cộng tiền hoặc lượt hai lần khi thông báo gửi lại.

Nếu chỉ biết lượt đã nhả nhưng 40.000 còn chưa rõ, không được coi quỹ đã hồi đủ 70.000. Đối chiếu quyền tiền ở nguồn có thẩm quyền trước. Không dùng số đếm lượt để thay bằng chứng ngân sách; cũng không tự giảm P của B xuống 30.000 vì chính sách đã cấm giảm một phần.

</details>

### Bài 3. Hết bình nên khách chọn phần còn hàng

Giỏ v1 gồm hai áo, mỗi áo 300.000, và một bình 200.000. Mã giảm cố định 80.000 khi tiền hàng trước giảm ít nhất 700.000, phí giao 30.000. Hệ thống giữ được hai áo và một lượt mã nhưng không có bình. Chưa nhận đơn, chưa thu tiền. Khách được đề nghị v2 chỉ gồm hai áo, vẫn phí 30.000. Chính sách không cho giữ ưu đãi nếu phương án mới không đạt ngưỡng.

Yêu cầu:

- Tính tổng v1 và v2, chỉ ra dữ liệu nào không được chuyển nguyên từ v1.
- Xác định hướng xử lý lượt mã tạm và quyền áo.
- Sau khi khách xác nhận v2 và đơn được nhận, một áo được trả theo chính sách hoàn đúng tiền hàng, không hoàn phí. Tính tiền hoàn và thu ròng.
- Viết hai tiêu chí bảo vệ gửi lại và phiên bản.

<details>
<summary>Tự đối chiếu bài 3</summary>

V1 là 800.000 − 80.000 + 30.000 = 750.000. V2 có tiền hàng 600.000, không đủ ngưỡng; tổng 600.000 + 30.000 = 630.000. Không mang mức giảm và phân bổ của v1 sang v2. Cũng không lấy 750.000 trừ giá bình thực trả 180.000 để ra 570.000, vì v1 chưa được nhận và v2 phải được báo giá theo điều kiện của nó.

Lượt mã tạm không còn cần cho v2 nên phải giải phóng bằng tác động có căn cứ, không chuyển sang đã dùng. Quyền hai áo có thể được chuyển/giữ tiếp cho v2 theo chính sách có kiểm soát phiên bản; nếu phải xin lại thì không để hai quyền cùng chiếm một nhu cầu. Không mặc định quyền cũ còn hạn vô tận trong lúc khách cân nhắc.

V2 không có giảm, nên một áo thực trả 300.000. Hoàn thành công một áo là 300.000; thu ròng 630.000 − 300.000 = 330.000, gồm một áo 300.000 và phí 30.000.

Hai tiêu chí mẫu: gửi lại xác nhận v1 không được tạo đơn v2 hoặc đồng ý thêm/bớt tiền; gửi lại cùng xác nhận v2 không tạo thêm đơn, giữ áo hoặc tác động nhả mã. Một thông báo cũ cấp mã cho v1 không được gắn sang v2 nếu v2 không đủ điều kiện.

</details>

### Bài 4. Bàn giao hồ sơ người thắng có hậu mãi và người thua có tiền muộn

Nguồn có hai áo 250.000 mỗi áo và một túi 100.000. Mã LAST60 còn một lượt, giảm 60.000 cho giỏ từ 600.000 tiền hàng trước giảm. Phí giao 20.000. Hai khách A/B đều muốn cả giỏ có mã; chính sách trọn phương án. A được cấp đủ quyền và đơn O-A được chấp nhận, đã thu 560.000. B không được nhận nhưng bị thu muộn 560.000. Giảm phân bổ theo giá trước giảm; sau khi A nhận đủ hàng, trả một áo, hàng kiểm tra đạt. Không hoàn phí và không trả lượt mã khi trả một phần.

Yêu cầu:

- Tính phân bổ giảm, tiền hoàn áo và thu ròng của A.
- Tính nghĩa vụ hoàn, thu ròng của B sau hoàn đủ và các quyền B không được có.
- Lập bảng nguồn cuối sau khi giải quyết cả hai và đưa áo trả lại bán.
- Viết bốn tiêu chí Given–When–Then về bản gửi lại, tiền muộn, hoàn đang chờ và dọn quyền cũ.

<details>
<summary>Tự đối chiếu bài 4</summary>

Giỏ trước giảm là 2 × 250.000 + 100.000 = 600.000. Hai áo được phân bổ 50.000 giảm, mỗi áo 25.000; túi được 10.000. Một áo thực trả 225.000, túi thực trả 90.000. Hàng sau giảm 540.000 cộng phí 20.000 bằng 560.000 đã thu.

A hoàn một áo 225.000; thu ròng 560.000 − 225.000 = 335.000, đối chiếu áo giữ 225.000 + túi 90.000 + phí 20.000. B có một nghĩa vụ hoàn 560.000 gắn khoản thu thật; sau hoàn đủ thì thu ròng 0. B không được có cam kết hàng, quyền giữ còn hiệu lực hoặc lượt mã đã dùng cho bản không nhận.

| Nguồn/chỉ tiêu cuối | Kết quả |
| :--- | ---: |
| Áo vật lý còn bán được | 1, chính là áo A trả đạt |
| Túi vật lý còn | 0 |
| Quyền hàng chờ xuất của A/B | 0/0 |
| LAST60 đã dùng/còn cấp | 1/0 |
| Hoàn A thành công | 225.000 |
| Hoàn B thành công | 560.000 |
| Thu ròng cộng hai khách | 335.000 |

Bốn tiêu chí có thể viết:

1. **Given** O-A đã chấp nhận theo cùng lần xác nhận, **When** A gửi lại, **Then** trả O-A, số đơn, quyền hàng và lượt LAST60 không tăng.
2. **Given** B không có phương án được nhận và nguồn đã thuộc A, **When** đối soát thấy khoản thu B 560.000, **Then** mở/tra cứu đúng nghĩa vụ hoàn B, không thu hồi túi hoặc lượt mã của A.
3. **Given** nghĩa vụ hoàn B đang có một lệnh 560.000 chưa rõ kết quả, **When** nhận lại thông báo thu hoặc yêu cầu hoàn, **Then** không mở khoản hoàn độc lập thứ hai; tra cứu và giữ giới hạn đang xử lý.
4. **Given** quyền của A đã chuyển sang O-A, **When** tác vụ hết hạn tạm phiên cũ chạy, **Then** không nhả quyền theo đơn hoặc trả LAST60; hàng A trả sau giao chỉ tăng nguồn khi có bằng chứng kiểm tra đạt.

Các số của bài này không cộng với LAST80 ở ca chính. Việc trả một áo tạo lại một áo bán được nhưng không tạo lại lượt LAST60.

</details>

## Câu hỏi tự kiểm tra

1. Khách đã có quyền giữ hàng còn hiệu lực nhưng khả dụng chung bằng 0. Có đủ căn cứ từ chối khách vì hết hàng không?
2. Vì sao một lượt toàn chương trình và một lượt theo khách không phải hai lần giảm giá?
3. Khi quyền ưu đãi chuyển từ tạm giữ sang sử dụng, số lượt còn cấp thay đổi thế nào?
4. Vì sao mất phản hồi giải phóng không đủ để cấp ngay nguồn đó cho khách tiếp theo?
5. Báo giá giỏ rút gọn trước nhận đơn khác với tính hoàn cho một dòng sau nhận đơn ở điểm nào?
6. Hết thời hạn lưu phản hồi nhanh có đồng nghĩa được quên lịch sử giữ, thu và hoàn của lần mua không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không. Khả dụng chung đo phần còn cấp cho yêu cầu mới; phần khách đang giữ đã bị trừ khỏi con số đó. Cần xác minh quyền của chính khách và điều kiện chấp nhận, không bắt họ xin lại từ số dư chung.
2. Đó là hai phạm vi hạn mức cùng kiểm soát một lần sử dụng ưu đãi. Cùng phải đạt nhưng mức giảm chỉ được tính và phân bổ một lần trên giỏ hợp lệ.
3. Không đổi: số giữ giảm một và số sử dụng tăng một. Trừ thêm lượt lúc nhận đơn sẽ tính hai tác động cho cùng quyền và có thể khóa sai nguồn còn bán.
4. Tác động nhả có thể chưa xảy ra, hoặc đã xảy ra nhưng chưa được biết. Cần tra cứu cùng quyền tại nguồn có thẩm quyền; suy đoán đã nhả có thể cấp trùng, còn nhả độc lập lần nữa có thể cộng nguồn hai lần.
5. Giỏ chưa nhận phải tính lại điều kiện ưu đãi trên phương án mới và lấy sự đồng ý phù hợp. Trả một phần của đơn đã nhận dùng phân bổ gốc cùng chính sách hậu mãi đã chốt, không mặc nhiên định giá lại toàn đơn theo chương trình hiện tại.
6. Không. Thời hạn bộ nhớ phản hồi và thời hạn lưu bằng chứng nghiệp vụ phục vụ hai mục đích khác nhau. Lịch sử vẫn phải đủ để nhận ra thông báo lặp, quyền đã chuyển và nghĩa vụ hoàn chưa giải quyết; hết bộ nhớ nhanh không biến lần cũ thành ý định mua mới.

</details>

## 11. Cách tổ chức một buổi chốt yêu cầu với các bên

Người phân tích không nên hỏi chung “hệ thống có chống tranh chấp không?”. Hãy đặt cùng một nhật ký trước đội bán hàng, ưu đãi, kho, thanh toán và hỗ trợ, rồi chốt từng câu:

- Nguồn chung thật sự nằm ở đâu, mỗi nguồn được đo bằng gì?
- Bản mua nào khách đã đồng ý và phần nào là bắt buộc đi cùng nhau?
- Điểm nào có thẩm quyền cấp quyền, điểm nào nhận cam kết và chúng liên kết ra sao?
- Quyền nào được giữ trước, trong bao lâu, khi nào chuyển hoặc nhả?
- Có cho mua thiếu hàng/không mã không, khách phải xác nhận lại thế nào?
- Người nào được kết luận hồ sơ chưa rõ, lấy bằng chứng từ đâu?
- Hủy/trả có trả lượt, ngân sách, giới hạn theo khách không; khác nhau theo từng loại tác động nào?
- Một lần gửi lại phải trả kết quả gốc gì và tình trạng hiện tại gì?

Ghi quyết định thành bảng quy tắc có phiên bản cùng ví dụ số. Nếu chưa chốt chính sách, để rõ “chưa quyết định” trong hồ sơ phân tích thay vì âm thầm chọn một quy tắc trong thiết kế kỹ thuật. Trong bản đặc tả đã nghiệm thu, mọi nhánh cần có người chịu trách nhiệm và kết quả quan sát được.

## Checklist nghiệm thu

- [ ] Xác định đúng biến thể, nguồn kho, chương trình, chủ thể và quỹ dùng chung; không nhân nguồn theo kênh hoặc tab.
- [ ] Gắn từng yêu cầu quyền với lần xác nhận và phiên bản hàng, giá, phí mà khách đã đồng ý.
- [ ] Chứng minh tổng quyền hàng còn hiệu lực không vượt nguồn và không đếm chồng quyền tạm với quyền theo đơn.
- [ ] Đối chiếu riêng lượt toàn chương trình, giới hạn khách và ngân sách; chuyển giữ sang dùng không trừ thêm.
- [ ] Kiểm đủ cả bốn kết quả hàng/ưu đãi và nhánh chưa rõ; chỉ nhận khi mọi điều kiện bắt buộc tại điểm chốt đạt.
- [ ] Cho tình huống quyền chia đôi có hạn xử lý, chủ hồ sơ và đường dừng; không giật quyền khách khác để làm đủ bộ.
- [ ] Phát lại yêu cầu giữ, nhận, nhả và thông báo tiền; xác nhận không tăng quyền, đơn, khoản thu hoặc hoàn ngoài ý định gốc.
- [ ] Chạy tác vụ hết hạn phiên cũ sau nhận đơn; xác nhận không thu hồi quyền đã chuyển hợp lệ.
- [ ] Với bản mua bớt hoặc không mã, tính lại tổng và lưu sự đồng ý mới; không đổi ngầm giá đã xác nhận.
- [ ] Kiểm tiền đến muộn của bản không nhận có nghĩa vụ hoàn đúng khoản thu, không lấy lại nguồn của người thắng.
- [ ] Đối chiếu hoàn từng đơn vị với phân bổ gốc; kiểm riêng bán lại hàng trả, hoàn lượt và hoàn phí theo chính sách.
- [ ] Từ số dư cuối truy ngược được quyền, xuất/nhập, mức giảm, khoản thu và hoàn; trạng thái chưa rõ có người chịu trách nhiệm.

## 12. Kết luận sử dụng khi phân tích một cuộc tranh chấp mới

Hai nguồn độc lập không tạo thành một cam kết hợp lệ chỉ bằng cách mỗi nguồn từng trả lời “còn”. Hãy bắt đầu từ phương án khách đã xác nhận, tách từng quyền hàng và ưu đãi, xác định nơi chốt có thẩm quyền rồi chứng minh cả tập quyền đủ tại lúc nhận đơn.

Khi chỉ một phần thành công, ưu tiên làm rõ bằng chứng và nghĩa vụ: quyền nào còn tạm, quyền nào đã theo đơn, quyền nào cần nhả, tiền nào thật sự đã thu và khoản nào còn phải hoàn. Không sửa giá ngầm, không cấp nguồn âm và không dùng một lần thử mới để quên tác động cũ.

Cuối cùng, kiểm chứng riêng từng sổ. Đơn, tồn, lượt mã, ngân sách, giới hạn khách và tiền có thể cùng sai theo những cách khác nhau. Một luồng đáng tin cậy vừa không hứa vượt nguồn, vừa không làm khách mất quyền đã được nhận hợp lệ, và vẫn giải thích được từng đồng hoàn khi đơn chỉ được trả một phần.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình thực tế, không thay thế chính sách của ca giả định. Cần kiểm tra phiên bản và hợp đồng của nền tảng được chọn; không suy ra mọi nền tảng đều giữ lượt mã hoặc hoàn lượt giống bài học.

1. [commercetools — Discount Codes](https://docs.commercetools.com/api/projects/discountCodes): tra điều kiện giỏ và các trường giới hạn áp dụng toàn chương trình, theo khách để xác định các phạm vi cần kiểm soát.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): tra sự khác nhau giữa tồn tại kho, khả dụng, đã cam kết, chưa bán được và hàng đang về; hỗ trợ tránh nhầm số hiển thị với nguồn có thể cấp.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): tra quy tắc nhận diện yêu cầu gửi lại, so sánh tham số và phạm vi lưu kết quả; đối chiếu việc chống lặp khoản thu/hoàn với lịch sử nghiệp vụ dài hạn.
