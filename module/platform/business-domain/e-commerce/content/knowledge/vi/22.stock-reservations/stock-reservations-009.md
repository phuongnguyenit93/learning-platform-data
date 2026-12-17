# Đảm bảo gửi lại yêu cầu giữ hoặc trả tồn không làm tăng giảm nhiều lần

> **Trọng tâm bài học:** Nhận diện cùng thao tác và cùng căn cứ giữ hoặc trả quyền theo đúng dòng, phần lượng, nguồn và phiên để gửi lại không tạo thêm tác động. **Nguyên tắc cốt lõi:** Phát lại kết quả có bằng chứng, bảo vệ cả trần quyền lẫn phần được quyết định cho phép thay đổi, không lấy số lần nhận thông điệp làm số lần cộng trừ hàng.

## Mục tiêu học tập

- Phân biệt danh tính lần truyền, thao tác, quyền giữ và căn cứ tác động trong một yêu cầu gửi lại.
- Thiết kế hợp đồng tương đương và ma trận phát lại, xung đột, đang xử lý hoặc cần đối chiếu.
- Tính và đối chiếu lượng cấp, còn hiệu lực, đã nhả, đã xuất cùng khả dụng ở từng mốc.
- Đặc tả cách chặn nhả trùng căn cứ, tác vụ hết hạn cũ và cạnh tranh nhả với xuất mà không xâm phạm quyền khác.
- Viết tiêu chí nghiệm thu riêng cho sổ hàng, ưu đãi và tiền khi mất phản hồi, đổi giỏ hoặc trả một phần.

## 1. Một lần nhận thông điệp không phải một lần thay đổi quyền hàng

Khách bấm thanh toán hai lần, ứng dụng gửi lại sau khi mất mạng, hệ thống kho trả kết quả chậm hoặc tác vụ hết hạn được chạy lại. Mỗi việc đều có thể làm hệ thống nhận nhiều thông điệp cho **một ý định giữ hàng hoặc một quyết định trả quyền giữ**. Nếu mỗi lần nhận lại trừ hay cộng tồn khả dụng, một khách có thể chiếm ba sản phẩm dù chỉ mua một; ngược lại, giải phóng lặp có thể tạo ra hàng có thể bán không tồn tại.

Ở bài này, **trả tồn** có nghĩa là trả lại phần quyền giữ chưa dùng về nguồn nhận đơn thích hợp. Nó không mặc nhiên là khách gửi trả hàng đã nhận. Hàng trả vật lý phải có chứng từ nhận, tình trạng chất lượng và quyết định đưa về nguồn bán riêng. Nhầm hai nghĩa sẽ khiến cả quy tắc chống lặp lẫn phép tính tồn sai từ đầu.

Mục tiêu phân tích không phải “mỗi thông báo chỉ tới một lần”. Điều cần đặc tả là:

- Nhiều lần truyền của cùng một thao tác nghiệp vụ chỉ tạo một kết quả có hiệu lực.
- Mọi lần gửi lại xác định được kết quả của thao tác gốc, kể cả khi quyền giữ nay đã hết hạn hoặc đã xuất hàng.
- Hai thao tác thật sự khác nhau vẫn được xét riêng, không bị chặn chỉ vì cùng khách, mã hàng, số lượng hoặc số tiền.
- Một quyết định hủy, giảm hoặc hết hạn không được làm phát sinh hai lần giải phóng chỉ vì các bên dùng hai mã yêu cầu khác nhau.
- Đơn, quyền giữ, ưu đãi và tiền được đối chiếu riêng. Một đơn không trùng chưa chứng minh giữ hàng, trừ mã hoặc hoàn tiền không trùng.

Các ca và chính sách dưới đây là dữ liệu giả định để học cách đặc tả nghiệp vụ. Thời hạn, mô hình chấp nhận đơn và chính sách hoàn phải được nhà bán lựa chọn rõ cho hệ thống thật.

## 2. Xác định đúng đơn vị cần chống lặp

### 2.1. Bốn danh tính phục vụ bốn câu hỏi

| Danh tính | Trả lời câu hỏi nào? | Ví dụ | Không thay thế được |
| :--- | :--- | :--- | :--- |
| Lần truyền | Đây là lần thông điệp nào được tiếp nhận? | `MSG-01`, `MSG-02` | Danh tính ý định mua hoặc tác động tồn |
| Thao tác nghiệp vụ | Người có quyền đã yêu cầu giữ hoặc nhả gì? | `HOLD-REQ-2209`, `RELEASE-REQ-01` | Mã thông báo do bên gửi tự sinh mỗi lần thử |
| Quyền giữ | Phần nguồn nào đang được bảo vệ cho nhu cầu nào? | `H-2209`, phiên tạm `T1` | Tổng lượng trên giỏ hay số lượng trong yêu cầu mới nhất |
| Căn cứ tác động | Quyết định hoặc chứng từ nào cho phép thay đổi lượng? | Hủy `C-01`, hết hạn phiên `T1`, xuất `S-01` | Chuỗi khóa chống gửi lại đơn thuần |

Một thao tác giữ có thể nhận ba lần truyền, cấp đúng một quyền giữ và trả ba phản hồi tham chiếu cùng kết quả. Một thao tác giải phóng có thể tham chiếu đúng một phần của quyền đó, dựa trên một quyết định hủy. Bốn danh tính liên kết với nhau nhưng không được gộp thành một trường “mã giao dịch”.

**Sai lầm tinh vi:** chỉ chống trùng `message_id`. Một đối tác có thể phát thông điệp mới với mã mới sau khi chưa nhận xác nhận, trong khi quyết định hủy vẫn là `C-01`. Nếu không nhận diện cùng căn cứ tác động, hệ thống vẫn cộng tồn hai lần dù bảng tiếp nhận không có mã thông báo trùng.

### 2.2. Phân biệt ba loại gửi lại

1. **Gửi lại cùng thao tác, cùng nội dung có ý nghĩa:** xử lý theo kết quả đã lưu hoặc tiếp tục theo dõi thao tác đang có; không tạo quyền hay lần nhả mới.
2. **Dùng cùng mã thao tác nhưng đổi nội dung:** phản hồi xung đột theo hợp đồng; không sửa kết quả gốc và không tự diễn giải thành thao tác tăng/giảm mới.
3. **Mã thao tác mới nhưng cùng căn cứ tác động:** đối chiếu quyết định nguồn và phần lượng đã áp dụng. Khóa truyền khác không cho phép giải phóng lần hai cùng phần hủy.

Ngoài ra còn có **ý định mới hợp lệ**. Khách chủ động mua thêm hoặc nhân viên phê duyệt một lần giảm khác có căn cứ mới. Trường hợp này phải qua kiểm tra hiện tại; không phát lại kết quả cũ chỉ vì sản phẩm và số lượng giống nhau.

## 3. Hợp đồng cho một yêu cầu giữ có thể gửi lại an toàn

### 3.1. Những nội dung cần ràng buộc

Bản đặc tả cần chỉ rõ một thao tác giữ được hiểu trong phạm vi nào, cho ai và dựa trên phiên xác nhận nào.

| Nhóm thông tin | Nội dung cần chốt | Lý do nghiệp vụ |
| :--- | :--- | :--- |
| Phạm vi thẩm quyền | Nhà bán, bể nguồn và miền nhận đơn liên quan | Không nhầm khóa của hai nhà bán hoặc hai nguồn độc lập |
| Chủ thể và nhu cầu | Lần xác nhận mua, dòng, phần số lượng; liên kết người có quyền | Cùng khách có thể mua hai lần, cùng đơn có nhiều dòng |
| Mã thao tác | Danh tính ổn định của đúng lần yêu cầu giữ | Các lần truyền phải cùng trỏ về thao tác gốc |
| Nội dung bất biến | Biến thể, đơn vị, số lượng, phạm vi nguồn, phiên giỏ và cam kết liên quan | Khóa cũ không được âm thầm đổi thành yêu cầu khác |
| Kết quả | Đã cấp, từ chối, đang xử lý hoặc cần đối chiếu; mã quyền nếu có | Mất phản hồi không bị hiểu thành chưa thực hiện |
| Hiệu lực | Phiên quyền, hạn có thẩm quyền và quan hệ với chuyển sang đơn | Giữ thành công trong quá khứ không chứng minh còn giữ ở hiện tại |
| Bằng chứng | Tham chiếu quyết định nguồn, tác động lượng và thời điểm hiệu lực | Đối chiếu được một kết quả với đúng sổ quyền |

Không nhất thiết mọi trường đều do khách cung cấp. Ngược lại, nhà bán và chủ thể có quyền phải được xác định từ ngữ cảnh đáng tin cậy, không chấp nhận việc sửa trường trong yêu cầu để mượn quyền của người khác. Khóa chống lặp không phải mật khẩu xem đơn.

Nếu một ý định đi qua ứng dụng, dịch vụ đặt hàng rồi dịch vụ tồn, các bên phải giữ được quan hệ danh tính xuyên suốt. Không coi cùng ý định là ba thao tác độc lập chỉ vì mỗi chặng có một mã kỹ thuật. Đồng thời, không gộp hai nhu cầu khác nhau chỉ vì chúng cùng đi qua một kênh.

### 3.2. “Cùng nội dung” là quy tắc nghiệp vụ

Hai bản gửi có thể đổi thứ tự trường hoặc cách biểu diễn tương đương mà vẫn là một yêu cầu. Ngược lại, giữ một áo ở kho được phép giao toàn quốc khác giữ một áo ở đúng kho nhận tại cửa hàng.

Ví dụ hợp đồng tương đương của nhà bán trong bài:

- `SKU-AO-DEN-M`, 1 chiếc, dòng `L1`, nhu cầu `D1`, phiên mua `V7`, cùng tập nguồn được phép: tương đương dù giao diện gửi thêm mã đo lượt truy cập.
- Cùng mã thao tác nhưng số lượng từ 1 thành 2: xung đột.
- Cùng số lượng nhưng đổi biến thể sang cỡ L: xung đột.
- Cùng dòng nhưng đổi phiên mua đã được người dùng xác nhận, làm đổi tập nguồn được phép: xung đột, trừ khi hợp đồng đã định nghĩa một thao tác sửa riêng.
- Đổi ngôn ngữ phản hồi không tạo quyền giữ mới; dữ kiện nghiệp vụ vẫn giữ nguyên.

Phải liệt kê rõ trường nào quyết định tương đương và trường nào chỉ mô tả lần truyền. Không để nhân viên hỗ trợ tự đoán “trông giống nhau nên chắc trùng”.

### 3.3. Không dùng thao tác giữ lại để tăng lượng

Giả sử `HOLD-REQ-A` đã cấp 2 chiếc. Gửi lại chính mã đó với lượng 3 không có nghĩa “giữ thêm một chiếc”. Nếu muốn sửa thành 3, nhà bán phải định nghĩa:

- Một thao tác thay đổi có danh tính riêng.
- Phiên quyền nền đang được sửa.
- Lượng đích hoặc lượng tăng, không dùng lẫn hai cách.
- Cách kiểm tra nguồn đủ cho phần tăng.
- Kết quả nếu không tăng được: giữ nguyên 2 hay hủy cả yêu cầu sửa.
- Cách phục hồi khi phản hồi của thao tác sửa bị mất.

Khóa của yêu cầu gốc tiếp tục xác định kết quả gốc. Không sửa bản gốc để che lịch sử, vì sau đó không còn giải thích được vì sao đã giữ 2 rồi mới tăng thêm 1.

## 4. Hợp đồng cho giải phóng quyền giữ

### 4.1. Giải phóng phải biết đang trả quyền nào

Một yêu cầu “cộng lại 1 áo vào tồn” thiếu căn cứ. Phải chỉ được:

- Quyền giữ gốc và đoạn quyền còn hiệu lực.
- Dòng hoặc phần nhu cầu liên quan.
- Nguồn sở hữu quyền: kho, bể nguồn, lô hoặc hạn mức khi có ý nghĩa.
- Lý do: hủy đã chấp thuận, giảm đã có hiệu lực, hết hạn phiên tạm hoặc quyết định dừng quá trình tạo đơn.
- Quyết định nguồn và phần lượng mà quyết định đó cho phép nhả.
- Phiên quyền nền, để thông báo cũ không tác động một quyền đã được chuyển hoặc thay thế.
- Lượng đã giải phóng thành công, lượng còn yêu cầu xử lý và bằng chứng kết quả chưa rõ.

Ví dụ `C-01` hủy một chiếc ở `L1` cho phép giải phóng đúng 1 chiếc chưa xuất của quyền `H-2209`. Việc gửi lại `C-01` không thể trở thành căn cứ nhả chiếc thứ hai.

### 4.2. Phân biệt lượng thay đổi và lượng đích

| Dạng yêu cầu | Nghĩa | Nguy cơ nếu nhận lặp như thao tác mới |
| :--- | :--- | :--- |
| Nhả thêm 1 | Giảm quyền hiện hành đi 1, theo một quyết định cụ thể | Nhả 1 rồi lại nhả 1 nữa |
| Giảm quyền về còn 2 | Đưa quyền đến lượng đích 2 trên phiên nền đã nêu | Bản cũ có thể ghi đè lần sửa hợp lệ về 3 hoặc lần xuất mới |
| Nhả phần còn lại | Nhả tất cả phần còn hiệu lực trong đúng phạm vi quyết định | Lần gửi lại có thể nhả cả phần mới được cấp sau đó |

Dạng lượng đích không tự động giải quyết mọi vấn đề gửi lại. Cần phiên nền và đối tượng bất biến. “Nhả phần còn lại” cũng phải chỉ rõ phần còn lại của phiên nào, ở thời điểm quyết định nào; không được hiểu là mọi quyền hiện tại cùng SKU.

Một lần nhả toàn phần của `T1` không được áp dụng cho `T2` được cấp hợp lệ sau đó. Một sự kiện hết hạn `T1` không được nhả lượng đã chuyển sang cam kết đơn `C1` nếu mô hình quy định `T1` đã kết thúc bằng chuyển quyền.

### 4.3. Hai lớp bảo vệ khác nhau

**Lớp thứ nhất: nhận diện thao tác gửi lại.** Cùng `RELEASE-REQ-01` và cùng nội dung phải trả lại kết quả đã có, không áp dụng lần nữa.

**Lớp thứ hai: bảo vệ quyền theo căn cứ nguồn.** Dù có `RELEASE-REQ-02`, nếu vẫn là phần hủy `C-01/L1/1 chiếc` đã áp dụng, không được nhả lần hai. Phải liên kết về tác động đã có hoặc trả kết quả trùng căn cứ theo hợp đồng.

Chỉ giới hạn “tổng nhả không vượt lượng cấp” là chưa đủ. Quyền được cấp 5, quyết định hủy chỉ 1; hai lệnh nhả 1 vẫn nằm dưới trần 5 nhưng đã làm mất thêm một quyền của phần khách còn mua. Muốn đúng phải bảo vệ cả **trần quyền** và **phạm vi quyền được quyết định cho phép thay đổi**.

## 5. Bất biến lượng và các sổ cần đối chiếu

### 5.1. Phương trình trên một phạm vi quyền không chồng lấn

Trong mô hình bài này, mỗi đơn vị quyền đã cấp chỉ được kết thúc bằng một nhánh hiệu lực: dùng cho xuất, giải phóng hoặc chuyển sang quyền kế tiếp có liên kết. Nếu đang phân tích một quyền đơn giản không có chuyển nguồn:

```text
Lượng đã cấp = Lượng còn hiệu lực + Lượng đã dùng cho xuất + Lượng đã giải phóng
Mọi số lượng đều không âm, dùng cùng đơn vị và cùng phạm vi quyền.
```

Khi chuyển giữ tạm sang quyền theo đơn hoặc đổi nguồn, phải bổ sung quan hệ chuyển. Không cộng cả quyền cũ đã kết thúc và quyền mới đang hiệu lực vào lượng giữ hiện hành. Không xem chuyển nguồn nội bộ là vừa tạo thêm nhu cầu vừa giải phóng hàng mới cho người khác.

Một mô hình chọn phân bổ con nằm trong quyền cha phải tính hợp của phạm vi, không trừ cha và con hai lần. Nếu phân bổ thay thế quyền cha, trạng thái kết thúc và liên kết kế thừa phải thể hiện rõ. Chống gửi lại không sửa được một công thức đã trừ chồng từ đầu.

### 5.2. Phương trình tồn khả dụng chỉ đúng với đúng hợp đồng nguồn

Với ca minh họa tồn vật lý hiện tại:

```text
Khả dụng = Vật lý hiện có − Phần không được bán − Quyền giữ hiện hành
```

Trong đó phần không được bán không bao gồm lượng đã được tính trong quyền giữ; các số cùng kho, biến thể, đơn vị và mốc đối chiếu. Đây không phải công thức mặc định cho mọi nhà bán. Nếu nguồn đã báo số ròng sau giữ, không được trừ giữ lần nữa; nếu có dự phòng, phải định nghĩa nó đã nằm trong phần không được bán hay cần tách riêng.

| Tác động thật | Vật lý | Quyền giữ | Khả dụng trong mô hình trên |
| :--- | :--- | :--- | :--- |
| Cấp quyền giữ 1 | Không đổi | Tăng 1 | Giảm 1 |
| Nhả 1 chưa xuất | Không đổi | Giảm 1 | Tăng 1 |
| Xuất 1 đã giữ | Giảm 1 | Giảm 1 | Không đổi vì phần đó đã bị bảo vệ trước |
| Nhận hàng trả chờ kiểm tra 1 | Tăng 1 | Không đổi | Không tăng nếu phần không được bán cùng tăng 1 |
| Duyệt bán lại hàng trả 1 | Không đổi | Không đổi | Tăng 1 do phần không được bán giảm |
| Gửi lại bất kỳ chứng từ đã áp dụng nào | Không đổi | Không đổi | Không đổi |

Giải phóng quyền chưa xuất không phải nhập vật lý. Nếu sau khi nhả 1 mà cả vật lý lẫn khả dụng đều tăng, cần kiểm tra có cộng sai loại biến động hay không.

### 5.3. Đúng cuối kỳ chưa đủ

Một lỗi có thể cấp trùng thêm 1 rồi nhả bù 1, làm số dư cuối nhìn đúng. Trong khoảng giữa, khách khác bị báo hết hàng hoặc một quyền khác bị hủy nhầm. Vì vậy nghiệm thu cần xem:

- Mỗi quyết định làm đổi lượng có đúng một tác động hiệu lực trong phạm vi được phép.
- Trong mọi mốc, lượng không vượt nguồn và quyền của nhu cầu khác không bị sử dụng.
- Các tác động bù có lý do riêng, không xóa lịch sử lỗi bằng cách sửa tổng.
- Có thể truy từ một dòng lượng về quyết định cấp, nhả, chuyển hoặc xuất.

## 6. Ma trận kết quả khi nhận lại yêu cầu

| Tình huống tại miền quyết định có thẩm quyền | Kết quả cần trả | Tác động tồn được phép |
| :--- | :--- | :--- |
| Chưa có thao tác và đủ điều kiện cấp | Kết quả cấp cùng mã quyền và phiên | Cấp một lần |
| Chưa có thao tác, nguồn không đủ | Từ chối rõ phạm vi và lý do | Không cấp một phần ngoài chính sách |
| Cùng thao tác đang được quyết định | Đang xử lý, cùng tham chiếu theo dõi | Không mở thêm luồng cấp hoặc nhả |
| Cùng thao tác đã thành công | Phát lại kết quả gốc; kèm tình hình hiện tại nếu hợp đồng có | Không thay đổi lượng |
| Cùng thao tác đã từ chối và quyết định là kết quả cuối | Phát lại từ chối gốc | Không thử cấp lại vì hàng vừa về |
| Cùng thao tác, nội dung có ý nghĩa khác | Xung đột; giữ kết quả gốc | Không sửa quyền hoặc số lượng |
| Chưa rõ tác động nguồn đã thực hiện hay chưa | Đang đối chiếu, theo dõi cùng danh tính | Không tự coi thất bại để tạo mã mới |
| Khác mã thao tác nhưng cùng phần hủy đã được nhả | Liên kết tác động đã có hoặc trùng căn cứ theo hợp đồng | Không nhả thêm |
| Căn cứ hủy mới hợp lệ cho phần chưa xuất khác | Kết quả mới sau kiểm tra phiên và lượng | Nhả đúng phần mới một lần |
| Cùng khóa nhưng người gọi không có quyền xem | Kết quả kiểm soát truy cập phù hợp | Không lộ kết quả gốc và không đổi quyền |

Sơ đồ sau đặt hai lớp bảo vệ vào cùng một cửa quyết định. Nhánh “mã thao tác mới” vẫn phải kiểm căn cứ đã áp dụng, không được đi thẳng đến cộng hoặc trừ lượng.

```mermaid
flowchart TD
    A["Nhận yêu cầu giữ hoặc nhả"] --> B{"Đúng chủ thể và phạm vi?"}
    B -- "Không" --> C["Từ chối truy cập; không lộ kết quả"]
    B -- "Có" --> D{"Đã có cùng danh tính thao tác?"}
    D -- "Có" --> E{"Nội dung nghiệp vụ tương đương?"}
    E -- "Không" --> F["Báo xung đột; giữ nguyên quyết định gốc"]
    E -- "Có" --> G{"Kết quả có bằng chứng cuối?"}
    G -- "Có" --> H["Phát lại kết quả; tách tình hình hiện tại"]
    G -- "Chưa" --> I["Theo dõi cùng hồ sơ; không tạo thao tác thay thế"]
    D -- "Chưa" --> J{"Căn cứ và phần lượng đã áp dụng?"}
    J -- "Đã áp dụng" --> K["Liên kết tác động cũ; không tác động lần hai"]
    J -- "Chưa áp dụng" --> L{"Đúng phiên, đủ quyền và nguồn?"}
    L -- "Không" --> M["Từ chối có căn cứ; không đổi lượng"]
    L -- "Chưa rõ" --> I
    L -- "Có" --> N["Chốt một tác động hiệu lực trong phạm vi"]
    N --> O["Lưu quyết định và bằng chứng lượng"]
    O --> P["Trả kết quả và tham chiếu tra cứu"]
```

“Chốt một tác động” là yêu cầu nghiệp vụ phải chứng minh khi hai bản gửi đầu tới đồng thời; sơ đồ không giả định việc đọc “chưa thấy thao tác” tự nó đã chống được cạnh tranh. Kết quả cuối có thể là cấp hoặc từ chối theo hợp đồng, còn tình trạng chưa rõ phải có luồng phục hồi riêng.

### Trả kết quả gốc khác mô tả quyền còn hiệu lực

`HOLD-REQ-2209` từng cấp 3 chiếc không có nghĩa hiện nay còn giữ 3. Sau hủy và xuất, kết quả gốc vẫn là “đã cấp 3, quyền H-2209”, còn tình hình hiện tại có thể là “đã nhả 1, dùng cho xuất 2, còn hiệu lực 0”.

Một phản hồi có thể biểu diễn hai lớp rõ ràng:

```json
{
  "request_ref": "HOLD-REQ-2209",
  "original_decision": {
    "result": "GRANTED",
    "reservation_ref": "H-2209",
    "granted_quantity": 3
  },
  "current_view": {
    "active_quantity": 0,
    "released_quantity": 1,
    "consumed_quantity": 2
  }
}
```

Đây là mẫu dữ liệu bàn giao, không phải quy định tên trường của một nền tảng. Giao diện phải nói rõ đang hiển thị quyết định gốc hay tình hình hiện tại. Không đổi quyết định gốc thành “từ chối” chỉ vì quyền nay không còn hiệu lực; cũng không hiển thị “đang giữ 3” từ phản hồi lịch sử.

## 7. Những cuộc cạnh tranh phải chốt đúng một kết quả

### 7.1. Hai lần gửi đầu cùng tới khi chưa có kết quả

Đọc “chưa thấy khóa” rồi hai luồng cùng cấp là không đạt yêu cầu. Hợp đồng phải yêu cầu cửa quyết định bảo đảm chỉ một thao tác có quyền tạo kết quả hiệu lực cho cùng danh tính. Luồng còn lại nhận cùng kết quả hoặc trạng thái đang xử lý.

BA cần mô tả đầu ra quan sát được, không chỉ yêu cầu “kiểm tra trùng trước khi ghi”. Nếu hai luồng nhận cùng lúc, sau khi đã ổn định phải chỉ có một quyền, lượng giữ đúng nhu cầu và một kết quả quyết định. Các lần truyền vẫn được lưu để hỗ trợ đối chiếu nhưng không tham gia cộng lượng.

### 7.2. Nhả cạnh tranh với xuất

Với 1 chiếc chưa xuất, yêu cầu nhả và xác nhận xuất không được cùng thắng cho chính chiếc đó.

- Nếu nhả có hiệu lực trước: lượng không còn được bảo vệ cho đơn; xuất sau phải bị chặn hoặc vào ngoại lệ nếu hàng thực tế đã rời kho.
- Nếu xuất có hiệu lực trước: không còn quyền chưa dùng để nhả. Hủy trước giao không thể dùng cùng thao tác cộng lại khả dụng; cần xử lý hậu quả thương mại và hàng đang đi theo chính sách.
- Nếu bằng chứng cho thấy hàng đã rời kho dù quyết định nhả đã có: giữ nguyên dấu vết cả hai, ghi ngoại lệ nguồn hàng; không xóa chứng từ để làm nhãn trông hợp lệ.

Không xác định bên thắng chỉ bằng đồng hồ thiết bị của khách hoặc thứ tự nhận hai bản tin ở màn hình. Cần căn cứ quyết định hiệu lực của miền sở hữu lượng và bằng chứng thực tế.

### 7.3. Hết hạn cạnh tranh với gia hạn hoặc chuyển quyền

Sự kiện hết hạn cần gắn đúng phiên quyền và hạn đã được chốt. Nếu gia hạn hợp lệ đã chuyển `T1/V1` sang `T1/V2`, thông báo hết hạn của `V1` không được nhả `V2`. Nếu giữ tạm đã chuyển sang quyền đơn, thông báo tạm không được nhả quyền đơn.

Ngược lại, nếu hết hạn và giải phóng đã có hiệu lực, gửi lại gia hạn cũ không hồi sinh quyền. Một lần cấp mới, nếu chính sách cho phép, phải có danh tính và kiểm tra nguồn riêng. Không dùng việc phát lại “gia hạn từng thành công” làm bằng chứng rằng quyền vẫn còn sau một quyết định khác.

## 8. Ví dụ hoàn chỉnh: giữ ba áo, nhả một lần và không tạo hàng ảo

### 8.1. Dữ kiện và chính sách

Nhà bán nhận đơn trả trước, chỉ chấp nhận khi có đủ quyền hàng và điều kiện tiền theo chính sách. Các số dưới đây tính theo chiếc, một biến thể áo tại kho A:

- Vật lý đạt điều kiện bán ban đầu: 10 chiếc; không có hàng bị chặn.
- Hai chiếc đang được giữ cho các đơn khác; các quyền này không thay đổi trong ca.
- Vì vậy khả dụng ban đầu: `10 − 0 − 2 = 8` chiếc.
- Ý định mua `PI-2209`, phiên `V7`, dòng `L1` mua 3 áo.
- `HOLD-REQ-2209` yêu cầu giữ 3, tạo quyền tạm `H-2209/T1`.
- Khi đơn `O-2209` được chấp nhận, quyền tạm chuyển thành quyền theo đơn, vẫn chỉ bảo vệ 3 chiếc, không trừ thêm 3 lần nữa.
- Một quyết định hủy `C-01` được chấp thuận cho 1 áo chưa xuất; `RELEASE-REQ-01` nhả đúng phần này.
- Hai áo còn lại xuất trong hai lần giao, mỗi lần 1. Sau đó khách trả 1 áo đã giao; hàng về chờ kiểm tra rồi được duyệt bán lại.

Tiền được chốt độc lập nhưng liên kết theo dòng: 3 áo × 300.000 = 900.000 đồng; giảm 90.000 phân đều, mỗi áo thực trả 270.000; phí giao 30.000 không hoàn trong ca. Thu ban đầu 840.000. Hủy 1 áo hoàn 270.000, trả 1 áo khác hoàn 270.000. Tổng hoàn thành công 540.000, thu ròng 300.000, bằng 1 áo khách giữ 270.000 cộng phí 30.000.

### 8.2. Diễn tiến lượng và thông điệp

| Mốc | Yêu cầu hoặc bằng chứng | Quyết định có hiệu lực | Vật lý | Không được bán | Giữ của O-2209 | Giữ khác | Khả dụng |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 0 | Ban đầu | Chưa cấp cho ca | 10 | 0 | 0 | 2 | 8 |
| 1 | `MSG-H1`, thao tác giữ 3 | Cấp H-2209 đúng 3 | 10 | 0 | 3 | 2 | 5 |
| 2 | Phản hồi mất; `MSG-H2` gửi lại cùng thao tác | Phát lại cùng quyền; không cấp thêm | 10 | 0 | 3 | 2 | 5 |
| 3 | Chấp nhận O-2209, chuyển quyền tạm | Quyền theo đơn thay quyền tạm | 10 | 0 | 3 | 2 | 5 |
| 4 | C-01 hủy 1, RELEASE-REQ-01 | Nhả 1; quyền còn 2 | 10 | 0 | 2 | 2 | 6 |
| 5 | Gửi lại RELEASE-REQ-01; một chặng khác gửi mã mới cho C-01 | Cùng căn cứ, không nhả thêm | 10 | 0 | 2 | 2 | 6 |
| 6 | Thông báo hết hạn của T1 tới sau chuyển quyền | Không áp dụng cho quyền theo đơn | 10 | 0 | 2 | 2 | 6 |
| 7 | Chứng từ S-01 xuất 1, rồi bản tin lặp S-01 | Dùng đúng 1 quyền; lần lặp không tác động | 9 | 0 | 1 | 2 | 6 |
| 8 | Chứng từ S-02 xuất 1 | Dùng nốt quyền còn lại | 8 | 0 | 0 | 2 | 6 |
| 9 | Nhận trả R-01 một áo, chờ kiểm tra | Nhận vật lý vào phần chưa bán | 9 | 1 | 0 | 2 | 6 |
| 10 | Kiểm tra Q-01 cho bán lại | Đưa đúng 1 về nguồn bán | 9 | 0 | 0 | 2 | 7 |

Không có mốc nào vật lý tăng vì hủy hoặc nhả quyền. Vật lý chỉ tăng khi thực nhận hàng trả. Không có mốc nào giao tiếp lần hai làm tăng giữ hoặc khả dụng.

### 8.3. Bảng bằng chứng cuối ca

| Đối tượng | Kết quả cuối cần chứng minh | Bằng chứng liên kết |
| :--- | :--- | :--- |
| HOLD-REQ-2209 | Một lần cấp 3, một quyền gốc | PI-2209/V7/L1, H-2209 |
| Quyền theo đơn | Cấp 3, nhả 1, dùng xuất 2, còn 0 | Chuyển T1 sang cam kết, C-01, S-01, S-02 |
| C-01 | Hủy đúng 1; tác động nhả 1 một lần | RELEASE-REQ-01 và mọi mã truyền/cầu nối trỏ về cùng tác động |
| Giao hàng | Hai chứng từ xuất, tổng 2, không nhân theo số thông báo | S-01 và S-02 khác nhau; bản lặp S-01 vẫn cùng chứng từ |
| Hàng trả | Nhận 1, đủ điều kiện bán lại 1 | R-01 liên kết một phần đã giao; Q-01 kiểm tra |
| Tiền | Thu 840.000, hoàn 540.000, ròng 300.000 | Hai nghĩa vụ hoàn khác nhau do hủy và trả; mỗi nghĩa vụ liên kết khoản thu và phần dòng |

Khi mở lại HOLD-REQ-2209 cuối ca, hệ thống vẫn giải thích được quyết định cấp 3 ban đầu nhưng không được hiển thị còn giữ 3. Khi mở lại RELEASE-REQ-01, phản hồi vẫn chỉ chứng minh đã nhả 1 ở C-01, không tự nhả thêm vì hiện có 1 áo trả đã bán lại.

### 8.4. Những lựa chọn thiết kế phải giải thích

1. **Giữ danh tính ý định và phiên xác nhận:** hàng và số lượng thuộc V7; bản gửi lại không chạy theo giỏ hiện tại mà vô tình giữ thêm.
2. **Chuyển quyền thay vì chồng quyền:** cam kết đơn kế thừa 3 chiếc, không cạnh tranh lại với chính quyền tạm của nó hoặc làm tổng giữ thành 6.
3. **Nhận diện căn cứ C-01 bên cạnh khóa yêu cầu:** ngăn hai chặng dùng hai mã khác nhau nhả cùng phần hủy.
4. **Giữ xuất và hàng trả là tác động riêng:** quyền đã dùng không được “nhả lại” khi nhận trả; kiểm tra chất lượng mới quyết định khả dụng tăng.
5. **Tách nghĩa vụ tiền khỏi biến động quyền hàng:** cùng số 270.000 ở hai lần hoàn không làm chúng trùng nhau, vì thuộc hai phần áo và hai căn cứ khác nhau. Gửi lại cùng nghĩa vụ mới là trường hợp không được hoàn lần hai.

### 8.5. Nhánh độc lập: tranh sản phẩm cuối

Một bình khác chỉ còn khả dụng 1, không thuộc bảng áo ở trên. Ý định A gửi hai thông điệp cùng thao tác giữ 1; ý định B là một lần mua khác cũng xin giữ 1.

- Nếu A thắng: hai lần truyền của A cùng tham chiếu một quyền 1; B không được cấp nếu không có nguồn khác được phép.
- Nếu B thắng: A bị từ chối theo quyết định đã chốt. Gửi lại thao tác A sau khi B hủy không tự biến từ chối cũ thành cấp mới. Khách A cần một lần xác nhận mới nếu muốn thử mua tiếp theo chính sách.
- Nếu kết quả của A chưa rõ: không tạo thao tác A2 chỉ để “thử lại cho chắc”; phải phục hồi bằng chứng thao tác A trước.
- Tiền của bên không có quyền tới muộn không tự lấy quyền của bên thắng. Cần xử lý tiền theo luồng phục hồi hoặc nghĩa vụ hoàn riêng.

Ca bình là nhánh độc lập, không cộng vào tồn hay tiền của O-2209.

## 9. Phục hồi khi mất phản hồi hoặc chưa rõ kết quả

### 9.1. Ba điều cần phân biệt

| Điều quan sát được | Điều chưa thể kết luận | Hướng đặc tả |
| :--- | :--- | :--- |
| Ứng dụng báo quá thời gian chờ | Quyền chưa được cấp | Giữ danh tính thao tác và tra kết quả |
| Dịch vụ đặt hàng chưa có mã quyền | Miền tồn chưa ghi quyền | Đối chiếu theo tham chiếu yêu cầu ở miền có thẩm quyền |
| Không thấy thông báo thành công | Giải phóng chưa xảy ra | Không tự cộng lại lần nữa; dùng bằng chứng tác động nguồn |
| Nguồn trả lỗi sau khi đã nhận yêu cầu | Tác động chắc chắn bằng 0 | Phân biệt từ chối trước tác động với kết quả chưa rõ |

Không thể hứa phát lại một kết quả chưa có bằng chứng. Trạng thái “đang đối chiếu” phải có đối tượng, người/luồng chịu trách nhiệm và điều kiện kết thúc, không phải nhãn treo vô hạn không ai quản lý.

### 9.2. Một hồ sơ phục hồi tối thiểu

Đối với thao tác nhả chưa rõ, màn hình hỗ trợ cần thấy:

- Yêu cầu gốc, nội dung đã ràng buộc và căn cứ C-01.
- Quyền/phiên và lượng trước quyết định.
- Các lần truyền, kết quả tiếp nhận và nguồn phản hồi.
- Tác động đã xác nhận, nếu có, cùng mã chứng từ hiệu lực.
- Lượng còn đang chờ xử lý; điều kiện ngăn thao tác khác dùng lại cùng căn cứ.
- Người có quyền chốt đính chính nếu các bằng chứng mâu thuẫn.

Nếu nguồn xác minh đã nhả 1, cập nhật kết quả về chính thao tác cũ. Nếu xác minh chắc chắn chưa nhả và căn cứ vẫn hợp lệ, tiếp tục thao tác đó theo cơ chế phục hồi được định nghĩa. Nếu đã xuất trước và không còn phần nhả, không sửa số để ép thao tác nhả thành công.

### 9.3. Không tạo bù trừ chỉ vì phản hồi mơ hồ

Cấp giữ bị mất phản hồi không cho phép tự nhả 1 “để cân bằng”, vì chưa chắc đã cấp và có thể nhả nhầm quyền mới. Tương tự, nhả bị mất phản hồi không cho phép giữ bù 1, vì sẽ tạo nhu cầu không tồn tại.

Một hành động bù phải dựa trên tác động thực tế đã xác minh, có danh tính, phạm vi và lý do riêng. Lịch sử không được biến thành các số cộng trừ mò cho đến khi tổng trùng màn hình mong muốn.

## 10. Thời hạn nhận diện, thay đổi giỏ và quyền truy cập

### 10.1. Hết hạn quyền khác hết thời hạn phát lại

Quyền giữ có thể hết hiệu lực sớm hơn thời gian khách quay lại hoặc thông điệp được gửi lại. Sau khi quyền kết thúc, vẫn cần đủ dấu vết để nhận ra một yêu cầu cũ không được cấp mới. Không lấy thời hạn giữ hàng làm thời hạn xóa mọi bằng chứng chống lặp.

Có thể phân lớp thông tin theo chính sách: phản hồi đầy đủ, kết luận rút gọn và dấu vết chống tái sử dụng. Mỗi lớp phải nói rõ giữ gì và khi nào cho phép xóa. Một hồ sơ đang có tác động chưa rõ không được xử lý như thao tác đã xác minh không có ảnh hưởng chỉ vì đến hạn dọn dữ liệu.

Không có một số giờ phù hợp cho mọi hệ thống. Cần xem hành trình mua, độ trễ nguồn, cơ chế gửi lại, ca hỗ trợ và thời gian tồn tại của các đối tượng liên quan. Điều quan trọng là không để xóa kết quả làm một ý định cũ bất ngờ được chạy lại như ý định mới.

### 10.2. Giỏ hiện tại không viết lại yêu cầu đã gửi

Khách giữ 2 ở V7 rồi sửa giỏ thành 1 ở V8. Gửi lại thao tác giữ của V7 vẫn phải nhận kết quả gốc hoặc xung đột nếu đã gắn nội dung V8 vào cùng mã. Giảm về 1 cần thao tác thay đổi riêng được chấp thuận, không dựa vào việc màn hình nay chỉ có 1.

Nếu khách quyết định mua thêm một đơn giống hệt, cần nhận diện đó là ý định mới và kiểm tra nguồn hiện tại. Không phát lại đơn cũ chỉ vì cùng giỏ. Cũng không dùng việc đổi khóa tự động sau mọi lỗi mạng để biến lần truyền lại thành mua thêm.

### 10.3. Chống lặp không thay kiểm soát quyền

Người biết mã thao tác không mặc nhiên được xem khách hàng, kho hay lịch sử của đơn. Các lần gửi lại vẫn phải kiểm tra người gọi có quyền với đúng nhu cầu và phạm vi dữ liệu. Khi khách đổi thiết bị hoặc chuyển từ khách vãng lai sang tài khoản, cần cơ chế liên kết đã xác minh; không tự tạo lại quyền chỉ vì chủ thể giao diện đổi.

Bản xuất đối chiếu chỉ chứa dữ liệu phục vụ vai trò. Nhân viên kho cần nguồn và lượng, không nhất thiết cần chi tiết phương thức trả tiền; người đối soát tiền không được sửa lượng giữ bằng cách ghi chú “đã hoàn”.

## 11. Đặc tả đầu ra cho đội sản phẩm và vận hành

Một bản bàn giao đủ dùng nên có các bảng sau:

1. **Danh tính và phạm vi tương đương:** thao tác nào, nguồn nào, trường nào bất biến; gửi lại khác nội dung xử lý ra sao.
2. **Cửa quyết định:** điều kiện cấp/nhả, quyền và phiên nền; ai sở hữu kết quả khi có cạnh tranh.
3. **Ma trận kết quả:** thành công, từ chối, đang xử lý, chưa rõ, xung đột, không đủ quyền; kết quả nào được phát lại.
4. **Liên kết căn cứ:** một hủy/giảm/hết hạn chỉ cho phép nhả phần nào; dùng nhiều mã không làm tăng quyền tác động.
5. **Bất biến lượng:** công thức nguồn, quyền cha/con, chuyển quyền và xuất; ví dụ chứng minh không trừ hoặc cộng chồng.
6. **Phục hồi:** bằng chứng để kết luận đã tác động hay chưa, quy tắc tiếp tục và can thiệp có kiểm soát.
7. **Trải nghiệm:** thông điệp cho khách phân biệt thao tác gốc với trạng thái hiện tại; đường tra kết quả khi mạng lỗi.
8. **Dữ liệu kiểm chứng:** nhật ký lần truyền tách khỏi sổ tác động, các mã tra ngược và giới hạn hiển thị.

Những câu hỏi cần chốt với bên nghiệp vụ:

- Một yêu cầu giữ được từ chối vì hết hàng có được đánh giá lại bằng cùng mã không, hay khách phải xác nhận ý định mới?
- Khi một phần quyền đã xuất, yêu cầu “nhả tất cả” được hiểu là nhả phần còn lại của phiên nào?
- Một quyết định hủy được truyền qua hai hệ thống có mã nguồn chung nào để chống tác động trùng?
- Ai xác minh khi nguồn kho và dịch vụ đơn đều báo thành công nhưng lượng thay đổi không khớp?
- Phản hồi phát lại hiển thị quyết định gốc, trạng thái hiện tại hay cả hai? Người dùng có thể nhầm chỗ nào?
- Khi đã chuyển quyền sang cam kết đơn, thông báo hết hạn tạm được ghi lịch sử ra sao mà không làm đổi lượng?

Nếu những câu trả lời này chưa rõ, ghi thành điểm cần quyết định. Không bù bằng các câu chung như “hệ thống tự xử lý trùng”.

## 12. Các tình huống nghiệm thu có thể kiểm chứng

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC-01 | Nguồn đủ 3, chưa có thao tác K | Hai lần truyền K cùng nội dung cùng tới | Một quyết định cấp, một quyền 3; tổng giữ không thành 6 |
| AC-02 | K đã cấp 3 nhưng phản hồi mất | Khách gửi lại K | Nhận cùng mã quyền và quyết định gốc; không tạo thêm tác động |
| AC-03 | K đã cấp 3 | Gửi lại K với lượng 4 | Xung đột; quyền gốc vẫn 3, không tăng 1 |
| AC-04 | K đã bị từ chối cuối vì thiếu hàng | Hàng mới về rồi K được gửi lại | Phát lại từ chối theo hợp đồng ca; không tự tạo nhu cầu mới |
| AC-05 | C-01 cho phép nhả 1 chưa xuất | Hai lần truyền cùng thao tác nhả | Nhả đúng 1, hai phản hồi cùng tham chiếu tác động |
| AC-06 | C-01 đã nhả 1 | Mã thao tác khác vẫn dùng cùng phần C-01 | Không nhả thêm; thể hiện liên kết/trùng căn cứ |
| AC-07 | Quyền cấp 5, C-01 chỉ hủy 1 | Hai lệnh cùng C-01 mỗi lệnh xin nhả 1 | Tổng nhả do C-01 vẫn 1 dù trần cấp là 5 |
| AC-08 | C-02 là hủy mới hợp lệ phần khác | Có yêu cầu mới, đúng phiên và đủ lượng chưa xuất | Nhả phần C-02 một lần; không bị gộp với C-01 vì trùng lượng |
| AC-09 | Một chiếc có thể xuất hoặc nhả | Hai thao tác cạnh tranh | Chỉ một kết quả lượng hiệu lực; bằng chứng thực tế mâu thuẫn có ngoại lệ |
| AC-10 | T1 đã chuyển sang cam kết đơn | Nhận hết hạn T1 lặp | Không nhả quyền theo đơn và không cộng khả dụng |
| AC-11 | T1/V2 đã gia hạn hợp lệ | Nhận hết hạn V1 | Không áp dụng hạn cũ lên V2 |
| AC-12 | K đang chưa rõ kết quả tại nguồn | Ứng dụng gửi lại và hỗ trợ cùng tra | Cùng hồ sơ theo dõi; không tạo K2 hoặc cấp bù mù |
| AC-13 | Một phần quyền đã xuất và kết thúc | Gửi lại nhả cũ hoặc dùng khóa cũ vào quyền mới | Không nhả hàng đã xuất hoặc quyền thuộc phiên mới |
| AC-14 | Hàng trả đã nhận chờ kiểm tra | Thông điệp nhận và kiểm tra bị gửi lại | Mỗi chứng từ tác động một lần; chỉ chất lượng đạt mới mở nguồn bán |
| AC-15 | Người gọi biết K nhưng không có quyền | Tra hoặc gửi lại K | Không lộ hồ sơ hoặc thay đổi quyền; trả kết quả truy cập phù hợp |
| AC-16 | Ca O-2209 kết thúc, hoàn hai phần thành công | Đối chiếu nhật ký và sổ hàng/tiền | Cấp 3 = nhả 1 + xuất 2; khả dụng 7; thu ròng 300.000; không tăng theo số bản tin |

Nghiệm thu phải nhìn được cả kết quả nghiệp vụ lẫn tác động từng sổ. Không chỉ kiểm tra mã phản hồi giống nhau hoặc số đơn cuối bằng một.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả quan sát được | Cách chỉnh đặc tả |
| :--- | :--- | :--- |
| Dùng mã thông báo làm khóa duy nhất | Mỗi lần bên gửi sinh mã mới lại trừ/cộng lượng | Thêm danh tính thao tác và căn cứ tác động ổn định |
| Khóa chỉ theo khách và SKU | Khách mua lần thứ hai bị phát lại quyền cũ | Gắn đúng lần xác nhận, dòng và phần nhu cầu |
| Đổi khóa tự động sau lỗi mạng | Một lần mua giữ nhiều lần | Tiếp tục tra cùng thao tác khi kết quả chưa rõ |
| Gửi lại giữ với lượng mới được coi là sửa | Không có bằng chứng tăng/giảm và kiểm tra nguồn | Tách thao tác sửa có phiên nền và lượng đích hoặc lượng tăng rõ |
| Nhả theo SKU mà không theo quyền | Lấy lượng của đơn khác hoặc phiên mới | Gắn quyền, đoạn nguồn, phiên và căn cứ |
| Chỉ kiểm tổng nhả không vượt tổng cấp | Cùng phần hủy vẫn nhả hai lần trong trần | Giới hạn theo cả quyền và từng căn cứ/phần lượng |
| Cho rằng lượng đích luôn chống lặp | Bản cũ ghi đè thay đổi mới | Ràng buộc phiên nền và kết quả thao tác bất biến |
| Cộng tồn vật lý khi nhả | Hủy đơn tạo thêm hàng trong kho | Phân biệt giải phóng quyền với nhập vật lý |
| Từ chối phát lại vì quyền hiện đã hết | Khách tưởng thao tác gốc chưa từng thành công | Tách kết quả gốc khỏi trạng thái hiện tại |
| Hết hạn cũ nhả mọi quyền cùng giỏ | Quyền theo đơn mất hàng sau chấp nhận | Theo phiên quyền và quan hệ chuyển, không theo giỏ hiện tại |
| Nhận trả hàng được dùng như nhả giữ cũ | Khả dụng tăng trước kiểm tra hoặc tăng hai lần | Dùng chứng từ nhận và chất lượng riêng, không hồi sinh quyền đã xuất |
| Chỉnh số dư tổng cho bằng nhau | Mất dấu lỗi trung gian và không tìm được đơn bị ảnh hưởng | Giữ chứng từ gốc, dùng đính chính có căn cứ và đối chiếu theo phần lượng |

Không đánh giá giải pháp chỉ bằng việc cuối ngày tồn không âm. Một ca gửi lại đã làm khách khác mất quyền mua hoặc làm hai đơn cùng có quyền với món cuối vẫn là lỗi nghiêm trọng dù sau đó có bút toán sửa.

## Bài thực hành

Các bài dưới đây độc lập với nhau và với O-2209. Dùng cùng đơn vị chiếc, không cộng dữ kiện giữa các bài.

### Bài 1. Hai lần truyền giữ và một giỏ đã thay đổi

Kho có vật lý bán được 8, không hàng chặn, giữ khác 2. Ý định I1/V3 xin giữ 2 áo bằng K1. Nguồn đã cấp H1 nhưng phản hồi bị mất. Ứng dụng gửi lại K1 với cùng V3; sau đó khách sửa giỏ thành 3 áo V4 và ứng dụng vẫn gửi K1. Chính sách yêu cầu lần sửa có thao tác riêng, thất bại tăng lượng không làm mất quyền cũ.

Hãy lập kết quả của từng lần, tính khả dụng sau mỗi lần và nêu dữ liệu còn thiếu để chấp nhận tăng lên 3. Vì sao “trả cùng phản hồi” chưa đủ nếu sổ giữ đã tăng thành 4?

<details>
<summary>Tự đối chiếu bài 1</summary>

Ban đầu khả dụng là 8 − 2 = 6. K1/V3 cấp 2 làm giữ H1 = 2 và khả dụng = 4. Lần gửi lại cùng K1/V3 trả lại quyết định cấp H1, không đổi lượng; khả dụng vẫn 4.

K1 gắn V4/lượng 3 xung đột với nội dung đã ràng buộc. Quyền H1 vẫn 2, khả dụng vẫn 4. Muốn tăng phải có thao tác sửa riêng, phiên H1 đang được sửa, lượng đích 3 hoặc lượng tăng 1, chính sách và nguồn đủ cho phần tăng; nếu tăng không được thì theo giả định giữ nguyên 2. Cần kết quả và cơ chế phục hồi cho chính thao tác sửa.

Phản hồi giống nhau không chứng minh không có tác động lặp. Nếu H1 hoặc một quyền ẩn khác đã giữ thêm 2, nguồn khả dụng thực tế sai dù khách thấy cùng mã H1. Phải đối chiếu số quyền và lượng ở miền nguồn, không chỉ thân phản hồi.

</details>

### Bài 2. Hai mã nhả cho cùng quyết định hủy

Quyền H2 cấp 5, chưa xuất. C2 được chấp thuận hủy đúng 1. R2 nhả 1 thành công nhưng phản hồi mất. Hệ thống A gửi lại R2; hệ thống B sinh R3, vẫn viện dẫn đúng C2 và cùng phần dòng. Kho còn có H9 của khách khác giữ 2. Sau đó xuất hợp lệ 2 chiếc thuộc H2.

Tính lượng H2 còn hiệu lực sau mỗi bước. Giải thích vì sao chỉ kiểm “không nhả quá 5” không đủ. Nếu sau xuất người mua được duyệt hủy thêm 1 phần chưa xuất bằng C3 thì có phải trùng C2 không?

<details>
<summary>Tự đối chiếu bài 2</summary>

H2 ban đầu 5. R2 theo C2 nhả 1, còn 4. Gửi lại R2 không đổi. R3 khác mã nhưng cùng phần C2 cũng không đổi; liên kết về tác động đã có hoặc trả trùng căn cứ theo hợp đồng. H9 luôn giữ nguyên 2, không được dùng để cân số của H2.

Xuất 2 thuộc H2 làm H2 còn 2; lịch sử H2: cấp 5 = nhả 1 + xuất 2 + còn 2. Nếu R3 nhả thêm 1 thì tổng nhả mới 2 vẫn thấp hơn 5, nhưng vượt căn cứ C2 và chiếm mất quyền của phần khách còn mua. Vì vậy phải kiểm cả căn cứ lẫn trần quyền.

C3 là quyết định mới cho một phần chưa xuất khác, nên không trùng C2 chỉ vì cùng lượng 1. Sau kiểm tra quyền, phiên và phạm vi hợp lệ, nhả C3 một lần làm H2 còn 1; lịch sử thành cấp 5 = nhả 2 + xuất 2 + còn 1. Mọi lần gửi lại C3 tiếp tục không nhả thêm.

</details>

### Bài 3. Hạn cũ, quyền mới và hàng trả

H3 tạm giữ 2 áo đã chuyển thành quyền theo đơn CMT3. Hạn của phiên tạm tới, tác vụ hết hạn được gửi ba lần. Sau đó chứng từ S3 xuất đủ 2; khách trả 1 về kho nhưng hàng còn chờ kiểm tra. Bản tin nhận trả RCV3 đến hai lần. Kho không có biến động nào khác, vật lý trước xuất là 6, hàng chặn 0, các đơn khác giữ 1.

Tính khả dụng ở các mốc chuyển quyền, nhận hết hạn cũ, sau xuất, sau nhận trả chờ kiểm tra và sau khi duyệt hàng trả bán lại. Xác định thao tác nào cần được xem là cùng tác động, thao tác nào là tác động mới hợp lệ.

<details>
<summary>Tự đối chiếu bài 3</summary>

Ngay trước chuyển, khả dụng = 6 − 0 − 2 − 1 = 3. Chuyển sang CMT3 thay quyền tạm, không cộng giữ, nên vẫn 3. Cả ba bản hết hạn cũ không có quyền nhả CMT3, vẫn 3.

S3 xuất 2: vật lý còn 4, giữ CMT3 còn 0, giữ khác 1, khả dụng = 3. S3 gửi lại không được xuất thêm. Nhận RCV3 một lần: vật lý 5, hàng chặn 1, khả dụng = 5 − 1 − 1 = 3. Lần nhận RCV3 lặp không thêm vật lý hoặc hàng chặn.

Duyệt chất lượng là tác động mới hợp lệ, tham chiếu đúng 1 áo nhận trả; nếu đạt bán lại thì hàng chặn về 0, khả dụng = 5 − 0 − 1 = 4. Không nhả H3 cũ để tạo tăng này vì H3 đã dùng hết cho xuất. Nhận trả và kiểm tra chất lượng có danh tính, căn cứ và tác động khác nhau; chúng không trùng nhau chỉ vì cùng 1 áo.

</details>

### Bài 4. Bàn giao phục hồi và nghiệm thu cho một lần mua

Nguồn áo có vật lý 7, hàng chặn 1, giữ khác 2. Ý định I4 xin 2, K4 đã cấp H4 nhưng miền đặt hàng chưa biết kết quả. Khách gửi lại K4, nhân viên hỗ trợ định tạo K5 giữ 2 để “đảm bảo có hàng”. Sau phục hồi, đơn được chấp nhận. Một hủy C4 nhả 1; hai thông điệp khác mã truyền cùng C4 xuất hiện. Áo còn lại xuất rồi được trả, đã kiểm tra đạt. Tiền: hai áo niêm yết 300.000/áo, giảm 60.000 chia đều, phí 20.000 không hoàn; một khoản thu đã thành công.

Hãy bàn giao: kết quả đối với K5; chuỗi lượng cuối; các căn cứ tác động; hai nghĩa vụ hoàn và thu ròng sau hoàn thành công; ít nhất bốn ca nghiệm thu chống lặp. Không giả định lỗi mạng là bằng chứng chưa cấp.

<details>
<summary>Tự đối chiếu bài 4</summary>

Ban đầu khả dụng = 7 − 1 − 2 = 4. K4 cấp 2 làm khả dụng = 2. K4 gửi lại phải phục hồi H4, không cấp thêm. K5 không được tạo để thay việc tra tác động chưa rõ của cùng ý định. Nếu sau này là một ý định mua thêm thật thì phải có xác nhận mới và qua kiểm tra riêng, không lấy lý do hỗ trợ làm căn cứ mua thêm.

C4 nhả đúng 1: H4 còn 1, khả dụng 3. Hai mã truyền cùng C4 không đổi lượng. Xuất áo còn lại: vật lý 6, hàng chặn 1, giữ H4 = 0, giữ khác 2, khả dụng vẫn 3. Nhận áo trả chờ kiểm tra: vật lý 7, hàng chặn 2, khả dụng 3. Kiểm tra đạt: hàng chặn về 1, khả dụng 4. Lịch sử H4: cấp 2 = nhả 1 + xuất 1; hàng trả không mở lại quyền H4.

Mỗi áo thực trả 270.000. Tổng thu = 600.000 − 60.000 + 20.000 = 560.000. Hủy C4 tạo nghĩa vụ hoàn 270.000; trả áo đã giao tạo nghĩa vụ khác 270.000. Hoàn thành công tổng 540.000, thu ròng 20.000 bằng phí không hoàn. Gửi lại một nghĩa vụ không được tạo khoản hoàn thứ hai; hai nghĩa vụ khác nhau không bị gộp chỉ vì trùng số tiền.

Các ca nghiệm thu mẫu:

- Cho trước K4 đã cấp nhưng mất phản hồi, khi nhận hai lần K4, thì cùng H4, tổng giữ của ý định là 2 và khả dụng là 2, không phải 0.
- Cho trước C4 chỉ hủy 1, khi nhận hai mã truyền cùng C4, thì nhả tổng 1 và H4 còn 1; căn cứ nguồn được bảo vệ ngoài khóa truyền.
- Cho trước áo còn lại đã xuất, khi nhận lại yêu cầu nhả thuộc H4, thì không cộng khả dụng từ quyền đã dùng; nhánh hủy trước xuất không còn áp dụng.
- Cho trước RCV4 đã nhận 1 chờ kiểm tra, khi nhận bản lặp RCV4, thì vật lý không tăng lần hai và chưa mở bán trước kết quả chất lượng.
- Cho trước hoàn C4 đang xử lý, khi gửi lại cùng nghĩa vụ hoặc nhận lại kết quả, thì không nhân số tiền; nghĩa vụ do hàng trả vẫn theo dõi riêng.

</details>

Khi đặc tả xong, hãy thử kể lại câu chuyện từ hai hướng: từ một yêu cầu đi đến đúng tác động, và từ một đơn vị thay đổi lượng lần ngược về đúng căn cứ. Nếu làm được cả hai mà gửi lại không tạo thêm quyền hoặc hàng có thể bán, mô hình mới bảo vệ được lời hứa với khách.

## Câu hỏi tự kiểm tra

1. Vì sao mã lần truyền khác nhau chưa đủ để kết luận có hai lần nhả hợp lệ?
2. Vì sao “tổng nhả không vượt tổng cấp” không bảo vệ đầy đủ phần khách vẫn còn mua?
3. Phát lại quyết định cấp ban đầu khác hiển thị lượng đang giữ hiện tại như thế nào?
4. Một yêu cầu “giảm về còn 2” có tự an toàn khi gửi lại sau một lần sửa mới không? Cần thêm căn cứ gì?
5. Vì sao hết hiệu lực giữ hàng không đồng nghĩa được xóa ngay mọi dấu vết chống lặp?
6. Hai khoản hoàn cùng 270.000 đồng có nhất thiết trùng không, và việc hoàn có chứng minh hàng đã bán lại được không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã lần truyền chỉ nhận diện đường đi thông điệp. Hai mã có thể cùng mang quyết định hủy C-01 cho một phần dòng; phải đối chiếu thao tác và căn cứ/phần lượng đã áp dụng để không nhả phần đó lần hai.
2. Một quyền cấp 5 nhưng C-01 chỉ hủy 1 vẫn bị sai nếu nhả hai lần mỗi lần 1: tổng 2 chưa vượt 5 nhưng đã vượt phần được C-01 cho phép. Cần kiểm cả trần quyền và phạm vi quyết định, không dùng trần tổng thay quyền tác động.
3. Quyết định gốc chứng minh từng cấp bao nhiêu và mã quyền nào. Lượng hiện tại còn phải trừ phần đã nhả, xuất hoặc chuyển; trả quyết định gốc không được cấp lại hay ghi đè tình hình hiện tại. Hai lớp nên được đặt tên rõ trong phản hồi.
4. Không. Yêu cầu đích cũ có thể ghi đè một lần tăng hoặc xuất mới. Cần quyền/đoạn quyền bất biến, phiên nền, danh tính thao tác và quyết định cho phép thay đổi; gửi lại thao tác đã có phải nhận kết quả cũ thay vì áp lại đích lên mọi trạng thái mới.
5. Khách và nguồn tích hợp có thể gửi lại sau khi quyền kết thúc. Nếu mất mọi dấu vết, ý định cũ dễ bị xem là mới và cấp thêm. Chính sách phải định nghĩa thời hạn từng lớp bằng chứng, đồng thời giữ luồng đối chiếu cho tác động chưa rõ; không dùng hạn giữ làm hạn xóa mặc định.
6. Không. Hủy một áo và trả một áo khác tạo hai nghĩa vụ khác căn cứ dù cùng tiền; gửi lại chính một nghĩa vụ mới là ca phải chống nhân đôi. Kết quả tiền không chứng minh tình trạng hàng: hàng trả chỉ mở nguồn bán sau chứng từ nhận và kết quả chất lượng phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Tách được mã lần truyền, thao tác, quyền giữ và căn cứ tác động, truy ngược hai chiều giữa chúng.
- [ ] Chốt phạm vi nhà bán, nhu cầu, dòng, nguồn, đơn vị và phiên để không gộp hai lần mua thật sự khác nhau.
- [ ] Có danh sách trường tương đương; dùng mã cũ với lượng hoặc biến thể mới trả xung đột mà không sửa quyền gốc.
- [ ] Hai bản gửi đầu đồng thời chỉ tạo một quyết định cấp và một lượng giữ hiệu lực cho cùng thao tác.
- [ ] Phản hồi phân biệt quyết định gốc với tình hình hiện tại; phát lại không hồi sinh quyền đã hết hoặc đã dùng.
- [ ] Mã nhả khác nhưng cùng căn cứ và phần hủy đã áp dụng không được giải phóng thêm.
- [ ] Kiểm cả lượng còn có thể nhả và lượng mà từng quyết định cho phép, không chỉ trần tổng đã cấp.
- [ ] Quyền cha/con và quyền chuyển tiếp không bị cộng giữ hoặc nhả chồng; hạn cũ không tác động phiên kế tiếp.
- [ ] Nhả cạnh tranh với xuất cho cùng đơn vị chỉ có một kết quả lượng hiệu lực; mâu thuẫn thực tế có đường đối chiếu.
- [ ] Mất phản hồi giữ nguyên hồ sơ thao tác; chỉ bù hoặc tiếp tục sau khi xác minh tác động, không tạo quyền thay thế mù.
- [ ] Ca O-2209 đối chiếu được cấp 3 = nhả 1 + xuất 2, khả dụng cuối 7, thu 840.000 và hoàn 540.000, thu ròng 300.000.
- [ ] Nhận trả và kiểm tra là các chứng từ riêng; lặp chứng từ không tăng vật lý, mở bán hoặc hoàn tiền thêm, và mọi lần tra vẫn kiểm quyền xem.

## Tài liệu tham khảo

1. [Amazon Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra danh tính do bên gọi giữ ổn định, sự tương đương về ý nghĩa và phản hồi khi gửi lại; dùng để đặt câu hỏi hợp đồng, không mặc định một khóa kỹ thuật đã bảo vệ mọi căn cứ hủy của nhà bán.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra việc ràng buộc khóa với tham số, kết quả phát lại và khác biệt theo phiên bản API. Không lấy thời hạn khóa hoặc cách phát lại của một nhà cung cấp thay chính sách lưu bằng chứng và phục hồi của sổ quyền hàng.
3. [commercetools — Reservations](https://docs.commercetools.com/api/projects/reservations): Tra quan hệ quyền giữ với dòng, nguồn tồn, số lượng, phiên bản và trạng thái để đối chiếu danh mục dữ liệu. Thời điểm giảm tồn và cách đặt tên trạng thái của nền tảng phải được ánh xạ rõ, không thay cho mô hình xuất vật lý giả định trong bài.
