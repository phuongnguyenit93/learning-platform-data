# Mô hình nguyên nhân, kết quả và ràng buộc logic

Khi một chức năng phụ thuộc vào nhiều điều kiện, chỉ liệt kê các đầu vào riêng lẻ thường chưa đủ để mô tả hành vi. Kết quả có thể thay đổi theo cách các điều kiện kết hợp, theo điều kiện nào được ưu tiên và theo những tổ hợp nào được phép xuất hiện. **Mô hình nguyên nhân-kết quả** giúp biểu diễn quan hệ logic từ điều kiện đầu vào đến kết quả. Các **ràng buộc logic** giúp loại bỏ tổ hợp không thể xảy ra hoặc xác định những điều kiện phải cùng đúng, phải loại trừ nhau.

Từ mô hình đó, người kiểm thử có thể xây dựng bảng quyết định, xác định các quy tắc cần bao phủ và tạo test case có kết quả mong đợi rõ ràng. Cách làm này đặc biệt hữu ích cho quy tắc nghiệp vụ có nhiều điều kiện như xác thực, tính phí, quyền truy cập, phê duyệt, thanh toán và xử lý đơn hàng.

Sau bài học, người học có thể:

- Phân biệt nguyên nhân, kết quả, điều kiện và hành động trong một quy tắc nghiệp vụ.
- Biểu diễn quan hệ AND, OR, NOT và các ràng buộc giữa các điều kiện.
- Nhận diện tổ hợp hợp lệ, không hợp lệ, loại trừ nhau và phụ thuộc lẫn nhau.
- Chuyển mô hình nguyên nhân-kết quả thành bảng quyết định.
- Rút gọn bảng mà vẫn giữ các quy tắc có ý nghĩa và tạo test case có thể truy vết.
- Kiểm tra tính đầy đủ, nhất quán và khả năng kiểm chứng của mô hình.

## 1. Nguyên nhân và kết quả trong thiết kế kiểm thử

Trong kỹ thuật mô hình nguyên nhân-kết quả (cause-effect graphing), **nguyên nhân** là điều kiện hoặc sự kiện đầu vào có thể ảnh hưởng đến hành vi; **kết quả** là đầu ra hoặc hành động quan sát được do các điều kiện đó tạo ra.

Ví dụ, với chức năng rút tiền ATM:

- Nguyên nhân có thể là thẻ hợp lệ, mã PIN đúng, tài khoản đang hoạt động, số tiền yêu cầu hợp lệ, số dư đủ, hạn mức ngày chưa bị vượt và ATM còn đủ tiền mặt.
- Kết quả có thể là giao dịch được chấp nhận, tiền được xuất, tài khoản được ghi nợ hoặc yêu cầu bị từ chối.

Mô hình không chỉ ghi “đầu vào A tạo ra kết quả B”. Nó thể hiện điều kiện nào phải đồng thời đúng, điều kiện nào chỉ cần một điều đúng, điều kiện nào phủ định một nhánh và điều kiện nào không thể cùng xuất hiện.

### 1.1. Phân biệt nguyên nhân, kết quả và hành động

| Thành phần | Ý nghĩa | Ví dụ rút tiền |
|---|---|---|
| Nguyên nhân (cause) | Điều kiện hoặc sự kiện được đánh giá | PIN đúng; tài khoản đang hoạt động |
| Kết quả (effect) | Trạng thái hoặc đầu ra logic phát sinh | Giao dịch được phép; yêu cầu bị từ chối |
| Hành động (action) | Việc hệ thống thực hiện khi kết quả được xác định | Xuất tiền; ghi nợ; trả mã lỗi |
| Ràng buộc (constraint) | Quy tắc giới hạn tổ hợp hoặc quan hệ giữa các điều kiện/kết quả | Không thể vừa xuất tiền vừa từ chối cùng một giao dịch |

Nguyên nhân thường được biểu diễn dưới dạng điều kiện đúng/sai để có thể lập bảng. Nếu đầu vào có nhiều giá trị, hãy chuyển chúng thành các điều kiện nghiệp vụ rõ ràng. Ví dụ, thay vì dùng nguyên nhân “số tiền rút”, có thể tạo điều kiện `amountValid` để chỉ ra số tiền dương, đúng bội số mệnh giá và không vượt giới hạn mỗi giao dịch.

### 1.2. Xác định phạm vi và giả định trước khi mô hình hóa

Mô hình chỉ đáng tin cậy khi phạm vi và quy tắc được xác nhận. Với ví dụ ATM trong bài, giả định:

1. Mỗi lần rút là một giao dịch riêng và không có phí giao dịch.
2. Chỉ chấp nhận số tiền dương, đúng bội số mệnh giá ATM hỗ trợ và không vượt giới hạn mỗi giao dịch.
3. Số dư phải đủ cho toàn bộ số tiền yêu cầu.
4. Hạn mức rút trong ngày phải còn đủ.
5. ATM phải có đủ tiền mặt để xuất toàn bộ số tiền.
6. Chỉ khi tất cả điều kiện hợp lệ thì hệ thống mới xuất tiền và ghi nợ.
7. Để minh họa bảng ưu tiên, hệ thống trả về lý do từ chối đầu tiên theo thứ tự kiểm tra được nêu ở phần sau.

Đây là quy tắc minh họa, không phải đặc tả chung cho mọi ATM. Hệ thống thực tế có thể có phí, hạn mức theo loại thẻ, xác minh bổ sung, chính sách tiết lộ thông tin và cách xử lý lỗi thiết bị khác nhau. Các khác biệt đó phải được đưa vào mô hình khi thuộc phạm vi sản phẩm.

## 2. Biểu diễn quan hệ logic

Mô hình nguyên nhân-kết quả thường sử dụng các phép logic để mô tả cách nhiều điều kiện tạo ra kết quả.

### 2.1. AND — tất cả điều kiện đều phải đúng

`A AND B` chỉ đúng khi cả A và B đều đúng. Trong nghiệp vụ, đây là dạng điều kiện “phải đồng thời thỏa mãn”.

Ví dụ: giao dịch chỉ được phép khi thẻ hợp lệ **và** PIN đúng **và** tài khoản đang hoạt động.

| A | B | A AND B |
|---|---|---|
| Sai | Sai | Sai |
| Sai | Đúng | Sai |
| Đúng | Sai | Sai |
| Đúng | Đúng | Đúng |

Nếu có nhiều điều kiện bắt buộc, chỉ cần một điều kiện sai thì kết quả cho phép phải sai.

### 2.2. OR — ít nhất một điều kiện đúng

`A OR B` đúng khi ít nhất một trong hai điều kiện đúng. OR logic thông thường là OR bao hàm: cả A và B cùng đúng thì biểu thức vẫn đúng.

Ví dụ: người dùng có thể xác minh bằng email **hoặc** số điện thoại; nếu chính sách cho phép cả hai phương thức cùng được đăng ký, trường hợp cả hai đúng vẫn hợp lệ.

| A | B | A OR B |
|---|---|---|
| Sai | Sai | Sai |
| Sai | Đúng | Đúng |
| Đúng | Sai | Đúng |
| Đúng | Đúng | Đúng |

Nếu nghiệp vụ yêu cầu “chỉ một trong hai”, OR bao hàm không đủ; cần dùng XOR hoặc ràng buộc loại trừ và xác định chính xác ý nghĩa.

### 2.3. NOT — phủ định điều kiện

`NOT A` đảo giá trị logic của A. Nếu `accountActive` biểu thị tài khoản đang hoạt động thì `NOT accountActive` biểu thị tài khoản không hoạt động.

NOT thường xuất hiện trong điều kiện từ chối, ngoại lệ hoặc trường hợp thiếu dữ liệu. Khi đặt tên biến, nên dùng tên khẳng định như `accountActive` và viết phủ định ở biểu thức. Tránh đặt biến phủ định lồng nhau như `notInvalid`, vì dễ làm người đọc hiểu sai.

### 2.4. Kết hợp nhiều phép logic

Ví dụ điều kiện cho phép rút tiền:

```text
withdrawalAllowed = cardValid
                    AND pinValid
                    AND accountActive
                    AND amountValid
                    AND balanceSufficient
                    AND dailyLimitAvailable
                    AND atmCashSufficient
```

Biểu thức trên thể hiện tất cả điều kiện phải đúng. Kết quả từ chối là phủ định của toàn bộ biểu thức:

```text
withdrawalRejected = NOT withdrawalAllowed
```

Theo định luật De Morgan, phủ định của phép AND tương đương OR các điều kiện phủ định:

```text
NOT (A AND B AND C)
    = (NOT A) OR (NOT B) OR (NOT C)
```

Điều này giúp xác định rằng giao dịch bị từ chối nếu có ít nhất một điều kiện bắt buộc không thỏa mãn. Tuy nhiên, biểu thức này chỉ cho biết có lỗi; nó chưa quyết định hệ thống sẽ hiển thị lý do nào khi nhiều điều kiện cùng sai. Thứ tự ưu tiên thông báo cần được mô hình hóa riêng nếu nghiệp vụ yêu cầu.

## 3. Ràng buộc logic giữa các nguyên nhân

Không phải mọi tổ hợp đúng/sai đều có thể xảy ra trong thực tế. Ràng buộc logic loại bỏ các tổ hợp không hợp lệ hoặc thể hiện sự phụ thuộc giữa các điều kiện. Một số tài liệu cause-effect graph dùng các ký hiệu E, I, O và R; tên gọi hoặc cách trình bày có thể khác nhau giữa tài liệu và công cụ. Cần ghi rõ định nghĩa được dùng trong dự án.

### 3.1. E — Exclusive: loại trừ nhau

Ràng buộc Exclusive có nghĩa là **tối đa một** nguyên nhân trong nhóm được đúng tại cùng thời điểm. Không có nghĩa bắt buộc phải có một nguyên nhân đúng.

Ví dụ: một đơn hàng chỉ được chọn tối đa một phương thức giao hàng đang áp dụng, như giao tiêu chuẩn hoặc giao nhanh. Nếu không chọn phương thức nào, hệ thống có thể yêu cầu người dùng chọn; vì vậy trường hợp cả hai sai vẫn có thể xảy ra.

Với A và B, ràng buộc loại trừ cấm trường hợp A và B cùng đúng:

```text
NOT (A AND B)
```

### 3.2. I — Inclusive: ít nhất một phải đúng

Ràng buộc Inclusive yêu cầu **ít nhất một** nguyên nhân trong nhóm phải đúng. Có thể có nhiều nguyên nhân cùng đúng.

Ví dụ: hồ sơ phải có ít nhất một phương thức liên hệ là email hoặc số điện thoại. Người dùng có thể cung cấp cả hai.

Với A và B:

```text
A OR B
```

### 3.3. O — One and only one: đúng duy nhất một

Ràng buộc này yêu cầu **chính xác một** nguyên nhân trong nhóm đúng. Nó kết hợp điều kiện “ít nhất một” và “tối đa một”.

Ví dụ: một yêu cầu chỉ có một loại định danh chính được chọn: số hộ chiếu hoặc căn cước. Nếu cả hai cùng được chọn hoặc không có loại nào được chọn, dữ liệu không hợp lệ theo quy tắc minh họa.

Với A và B:

```text
(A OR B) AND NOT (A AND B)
```

### 3.4. R — Requires: phụ thuộc bắt buộc

Ràng buộc Requires thể hiện rằng nếu một nguyên nhân đúng thì một nguyên nhân khác cũng phải đúng.

Ví dụ: nếu người dùng chọn áp dụng ưu đãi sinh viên thì trạng thái sinh viên phải được xác minh.

```text
studentDiscountSelected -> studentStatusVerified
```

Nếu ưu đãi không được chọn, trạng thái xác minh có thể đúng hoặc sai tùy quy tắc. Vì vậy, Requires không đồng nghĩa hai điều kiện luôn có cùng giá trị.

### 3.5. Bảng so sánh ràng buộc

| Ràng buộc | Điều kiện | Cho phép cả hai cùng đúng? | Cho phép cả hai cùng sai? |
|---|---|---|---|
| Exclusive (E) | Tối đa một đúng | Không | Có |
| Inclusive (I) | Ít nhất một đúng | Có | Không |
| One and only one (O) | Chính xác một đúng | Không | Không |
| Requires (R) | A đúng thì B phải đúng | Có, nếu A và B đúng | Có, nếu A sai và B sai |

Với Requires, trường hợp A đúng/B sai bị cấm; các tổ hợp còn lại được phép theo riêng ràng buộc này. Những ràng buộc khác hoặc quy tắc nghiệp vụ vẫn có thể loại bỏ thêm tổ hợp.

## 4. Ràng buộc giữa các kết quả

Ngoài điều kiện đầu vào, kết quả cũng có thể có quan hệ bắt buộc. Ví dụ trong giao dịch ATM:

- Nếu tiền được xuất thì giao dịch phải được ghi nợ đúng số tiền.
- Nếu giao dịch bị từ chối thì không được xuất tiền.
- Không thể vừa xuất tiền vừa trả kết quả từ chối cho cùng một giao dịch.
- Nếu hệ thống báo thành công thì phải có mã giao dịch hoặc bằng chứng xác nhận theo hợp đồng.

Có thể biểu diễn một số quan hệ như sau:

```text
cashDispensed -> accountDebited
withdrawalRejected -> NOT cashDispensed
withdrawalRejected -> NOT accountDebited
```

Ràng buộc giữa kết quả giúp kiểm tra tính nhất quán của hành động. Một phản hồi API báo từ chối nhưng tài khoản vẫn bị ghi nợ là vi phạm quan hệ logic, ngay cả khi mã lỗi được trả đúng.

## 5. Xây dựng mô hình nguyên nhân-kết quả từng bước

Một mô hình có ích cần được xây dựng từ quy tắc có thể kiểm chứng, không phải từ phỏng đoán về cách mã nguồn đang hoạt động.

### 5.1. Bước 1: xác định phạm vi và đầu ra cần kiểm tra

Chọn một chức năng hoặc quyết định cụ thể. Xác định đầu ra có ý nghĩa: chấp nhận/từ chối, số tiền, trạng thái, thông báo, hành động phụ hoặc sự kiện phát ra.

Với ví dụ ATM, phạm vi là quyết định có cho phép một yêu cầu rút tiền và có xuất tiền/ghi nợ hay không. Các vấn đề như đổi PIN, nuốt thẻ, lỗi phần cứng hoặc hoàn tiền sau sự cố nằm ngoài phạm vi trừ khi được thêm vào yêu cầu.

### 5.2. Bước 2: trích xuất nguyên nhân

Tách câu yêu cầu thành các điều kiện đơn giản, có thể đánh giá đúng hoặc sai. Với ví dụ:

| ID | Nguyên nhân | Giá trị Đúng có nghĩa là |
|---|---|---|
| C1 | `cardValid` | Thẻ hợp lệ và được hệ thống chấp nhận |
| C2 | `pinValid` | PIN khớp với thẻ đang sử dụng |
| C3 | `accountActive` | Tài khoản đang hoạt động |
| C4 | `amountValid` | Số tiền dương, đúng mệnh giá và trong giới hạn mỗi giao dịch |
| C5 | `balanceSufficient` | Số dư đủ cho số tiền yêu cầu |
| C6 | `dailyLimitAvailable` | Hạn mức ngày còn đủ cho số tiền yêu cầu |
| C7 | `atmCashSufficient` | ATM có đủ tiền mặt để xuất toàn bộ số tiền |

Một nguyên nhân nên biểu diễn một điều kiện rõ ràng. Nếu `amountValid` gộp quá nhiều quy tắc như số tiền dương, đúng mệnh giá và không vượt giới hạn, có thể tách thành các nguyên nhân nhỏ hơn nếu cần kiểm tra từng lỗi riêng.

### 5.3. Bước 3: xác định kết quả

| ID | Kết quả | Điều cần quan sát |
|---|---|---|
| E1 | `withdrawalAllowed` | Giao dịch được chấp nhận |
| E2 | `cashDispensed` | ATM xuất đúng số tiền yêu cầu |
| E3 | `accountDebited` | Tài khoản bị ghi nợ đúng số tiền |
| E4 | `withdrawalRejected` | Giao dịch bị từ chối |

Nếu cần kiểm tra lý do từ chối riêng, có thể thêm các kết quả `invalidCard`, `invalidPin`, `accountBlocked`, `invalidAmount`, `insufficientBalance`, `dailyLimitExceeded` và `atmInsufficientCash`. Khi đó cần xác định quy tắc ưu tiên hoặc cho phép nhiều lỗi cùng được báo.

### 5.4. Bước 4: nối nguyên nhân với kết quả

Trong ví dụ đơn giản, giao dịch chỉ được phép khi tất cả C1 đến C7 đúng:

```text
E1 = C1 AND C2 AND C3 AND C4 AND C5 AND C6 AND C7
E4 = NOT E1
E2 = E1
E3 = E1
```

Quan hệ `E2 = E1` và `E3 = E1` thể hiện giả định của ví dụ rằng chấp nhận giao dịch sẽ dẫn đến cả xuất tiền và ghi nợ. Hệ thống thực tế có thể có trạng thái trung gian hoặc cơ chế bù trừ khi thiết bị xuất tiền gặp lỗi. Nếu có, cần mô hình hóa các trạng thái và sự kiện riêng thay vì gộp tất cả thành một kết quả.

Sơ đồ logic:

```mermaid
flowchart LR
    C1[ C1: Thẻ hợp lệ ] --> G[AND]
    C2[ C2: PIN đúng ] --> G
    C3[ C3: Tài khoản hoạt động ] --> G
    C4[ C4: Số tiền hợp lệ ] --> G
    C5[ C5: Đủ số dư ] --> G
    C6[ C6: Còn hạn mức ngày ] --> G
    C7[ C7: ATM đủ tiền mặt ] --> G
    G --> E1[Cho phép giao dịch]
    G --> E2[Xuất tiền và ghi nợ]
    G --> N[NOT]
    N --> E3[Từ chối giao dịch]
```

Sơ đồ thể hiện quan hệ logic, không mô tả thứ tự gọi hàm hoặc kiến trúc phần mềm. Nếu cần mô tả ưu tiên xử lý, hãy dùng bảng quyết định hoặc mô hình luồng riêng.

### 5.5. Bước 5: xác định ràng buộc và tổ hợp không thể xảy ra

Rà soát các nguyên nhân có quan hệ loại trừ, phụ thuộc hoặc bắt buộc. Ví dụ:

- `pinValid` đúng chỉ có ý nghĩa khi thẻ được nhận diện; nếu thẻ không hợp lệ thì bước xác minh PIN không được thực hiện. Đây là quan hệ về thứ tự/điều kiện đánh giá, không nhất thiết là ràng buộc dữ liệu đầu vào.
- Nếu `cashDispensed` đúng thì `accountDebited` phải đúng theo quy tắc của ví dụ.
- `withdrawalRejected` và `withdrawalAllowed` không thể cùng đúng.
- `cashDispensed` và `withdrawalRejected` không thể cùng đúng.

Phân biệt **tổ hợp không thể xảy ra trong dữ liệu** với **điều kiện không được đánh giá do thứ tự xử lý**. Ví dụ, PIN đúng có thể tồn tại trong dữ liệu xác thực nhưng hệ thống không kiểm tra PIN nếu thẻ bị từ chối ở bước đầu. Không nên gán `pinValid = false` chỉ vì bước xác minh chưa được chạy; cần dùng trạng thái “không áp dụng/chưa đánh giá” nếu mô hình cần phân biệt.

## 6. Chuyển mô hình thành bảng quyết định

Bảng quyết định liệt kê các tổ hợp điều kiện và hành động tương ứng. Nó giúp kiểm tra mô hình có bỏ sót trường hợp, tạo kết quả mâu thuẫn hoặc đưa vào tổ hợp không hợp lệ hay không.

### 6.1. Bảng quyết định đầy đủ và bảng rút gọn

Với `n` điều kiện Boolean độc lập, có tối đa (2^n) tổ hợp. Bảy nguyên nhân C1-C7 có thể tạo 128 tổ hợp. Nếu nhiều điều kiện bắt buộc phải đúng đồng thời, không nhất thiết phải viết 128 cột riêng. Có thể dùng bảng rút gọn với ký hiệu `—` cho biết điều kiện không ảnh hưởng đến quy tắc đó hoặc không cần xét sau khi đã có kết quả từ chối.

Tuy nhiên, chỉ được rút gọn khi có căn cứ. Không dùng `—` để che một điều kiện mà kết quả thực tế vẫn phụ thuộc vào nó.

### 6.2. Bảng quyết định theo thứ tự ưu tiên

Để minh họa lý do từ chối đầu tiên, giả định hệ thống kiểm tra theo thứ tự: thẻ, PIN, trạng thái tài khoản, số tiền, số dư, hạn mức ngày, rồi tiền mặt ATM. Khi một điều kiện thất bại, các điều kiện sau không được xét để chọn lý do trả về.

| Điều kiện / Hành động | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| C1. Thẻ hợp lệ? | Không | Có | Có | Có | Có | Có | Có | Có |
| C2. PIN đúng? | — | Không | Có | Có | Có | Có | Có | Có |
| C3. Tài khoản hoạt động? | — | — | Không | Có | Có | Có | Có | Có |
| C4. Số tiền hợp lệ? | — | — | — | Không | Có | Có | Có | Có |
| C5. Đủ số dư? | — | — | — | — | Không | Có | Có | Có |
| C6. Còn hạn mức ngày? | — | — | — | — | — | Không | Có | Có |
| C7. ATM đủ tiền mặt? | — | — | — | — | — | — | Không | Có |
| **Hành động** | | | | | | | | |
| Từ chối giao dịch | X | X | X | X | X | X | X | |
| Lý do | Thẻ không hợp lệ | PIN sai | Tài khoản không hoạt động | Số tiền không hợp lệ | Không đủ số dư | Vượt hạn mức ngày | ATM không đủ tiền | — |
| Xuất tiền | | | | | | | | X |
| Ghi nợ tài khoản | | | | | | | | X |

Trong bảng, `—` có nghĩa điều kiện phía sau không ảnh hưởng đến quyết định đã được xác định bởi điều kiện thất bại trước đó. Bảng này thể hiện **ưu tiên thông báo**, không phải tất cả các lỗi có thể tồn tại trong cùng một yêu cầu. Nếu sản phẩm muốn trả về danh sách nhiều lỗi cùng lúc, cần mô hình hóa kết quả theo cách khác.

### 6.3. Bảng quyết định không ưu tiên

Nếu hệ thống chỉ cần quyết định cho phép hay từ chối, không cần chọn một lý do duy nhất, có thể dùng bảng tổng quát:

| Điều kiện | R1: tất cả hợp lệ | R2: ít nhất một điều kiện sai |
|---|---|---|
| C1 đến C7 đều đúng | Có | Không |
| Có ít nhất một trong C1 đến C7 sai | Không | Có |
| **Cho phép giao dịch** | Có | Không |
| **Từ chối giao dịch** | Không | Có |

Bảng rút gọn này phù hợp với quyết định nhị phân, nhưng không đủ để kiểm tra lý do từ chối. Khi cần xác minh từng nhánh lỗi, dùng bảng ưu tiên ở phần trước hoặc bổ sung các quy tắc riêng.

## 7. Tạo test case từ bảng quyết định

Mỗi cột quy tắc có thể tạo thành một test case hoặc một nhóm test. Test case nên thiết lập các điều kiện sao cho chỉ quy tắc cần kiểm tra thay đổi, đồng thời xác minh kết quả và tác động phụ.

| ID | Quy tắc | Dữ liệu/tiền điều kiện | Kết quả mong đợi |
|---|---|---|---|
| TC-ATM-001 | R1 | Thẻ không hợp lệ; các điều kiện khác có thể đúng | Từ chối với lý do thẻ không hợp lệ; không xuất tiền, không ghi nợ |
| TC-ATM-002 | R2 | Thẻ hợp lệ; PIN sai | Từ chối với lý do PIN sai; không xuất tiền, không ghi nợ |
| TC-ATM-003 | R3 | Thẻ hợp lệ; PIN đúng; tài khoản không hoạt động | Từ chối vì tài khoản không hoạt động |
| TC-ATM-004 | R4 | Thẻ, PIN và tài khoản hợp lệ; số tiền bằng 0 hoặc sai mệnh giá | Từ chối vì số tiền không hợp lệ |
| TC-ATM-005 | R5 | Các điều kiện trước hợp lệ; số dư nhỏ hơn số tiền yêu cầu | Từ chối vì không đủ số dư; số dư không bị thay đổi |
| TC-ATM-006 | R6 | Các điều kiện trước hợp lệ; hạn mức còn lại nhỏ hơn số tiền yêu cầu | Từ chối vì vượt hạn mức ngày |
| TC-ATM-007 | R7 | Các điều kiện trước hợp lệ; ATM không đủ tiền mặt | Từ chối vì ATM không đủ tiền; tài khoản không bị ghi nợ |
| TC-ATM-008 | R8 | Tất cả C1-C7 đều đúng | Xuất đúng số tiền và ghi nợ đúng một lần, đúng số tiền |

### 7.1. Xác minh kết quả phụ và bất biến

Không chỉ kiểm tra lý do hoặc mã phản hồi. Với mỗi trường hợp từ chối, cần xác minh:

- Không xuất tiền.
- Không ghi nợ tài khoản.
- Không tạo giao dịch thành công.
- Không làm thay đổi hạn mức hoặc số dư ngoài quy tắc.
- Có ghi nhận lý do và trạng thái phù hợp theo hợp đồng.

Với trường hợp thành công, xác minh số tiền xuất và số tiền ghi nợ khớp nhau, giao dịch chỉ được ghi nhận một lần và trạng thái tài khoản sau giao dịch đúng.

### 7.2. Bao phủ từng điều kiện độc lập

Trong bảng ưu tiên, một test cho R1 có thể không đánh giá PIN hoặc số dư. Điều đó không có nghĩa các điều kiện này đã được kiểm tra cả hai giá trị. Hãy đảm bảo mỗi nguyên nhân có ít nhất một test thể hiện giá trị đúng và một test thể hiện giá trị sai trong ngữ cảnh mà điều kiện được đánh giá.

Ví dụ, C5 `balanceSufficient` cần được kiểm tra khi C1-C4 đều đúng. Nếu C1 sai, kết quả từ chối đã được quyết định trước và test đó không cung cấp bằng chứng về cách hệ thống xử lý số dư.

## 8. Ràng buộc logic và kiểm tra tính hợp lệ của mô hình

Sau khi lập bảng, cần rà soát xem các quy tắc có bao phủ đúng miền và không mâu thuẫn.

### 8.1. Kiểm tra tổ hợp bị cấm

Ví dụ hồ sơ có hai lựa chọn định danh chính A và B, yêu cầu đúng một lựa chọn:

| A | B | Hợp lệ theo ràng buộc O? |
|---|---|---|
| Sai | Sai | Không |
| Sai | Đúng | Có |
| Đúng | Sai | Có |
| Đúng | Đúng | Không |

Nếu bảng quyết định có quy tắc cho cả hai lựa chọn cùng đúng, cần xem lại vì quy tắc đó mâu thuẫn với ràng buộc O.

### 8.2. Kiểm tra phụ thuộc

Với điều kiện `discountSelected -> membershipVerified`, tổ hợp `discountSelected = true` và `membershipVerified = false` là không hợp lệ. Các tổ hợp còn lại vẫn có thể hợp lệ theo riêng ràng buộc này.

Khi lập test, cần kiểm tra cả:

- Ưu đãi được chọn và thành viên đã xác minh: xử lý theo quy tắc.
- Ưu đãi được chọn nhưng chưa xác minh: từ chối hoặc yêu cầu xác minh.
- Không chọn ưu đãi, trạng thái xác minh đúng hoặc sai: không áp dụng ưu đãi.

### 8.3. Kiểm tra tính đầy đủ và mâu thuẫn

Các câu hỏi cần rà soát:

- Mỗi tổ hợp hợp lệ trong phạm vi có quy tắc xử lý chưa?
- Có tổ hợp nào bị gán hai hành động đối nghịch không?
- Có kết quả nào không thể xảy ra theo ràng buộc nhưng vẫn xuất hiện trong bảng không?
- Có điều kiện nào không bao giờ ảnh hưởng đến kết quả do bị che bởi điều kiện khác không?
- Các quy tắc có chồng lấn và tạo ra hai kết quả khác nhau không?
- Các trường hợp không được đề cập có hành vi mặc định rõ ràng không?

Một bảng có thể bao phủ mọi cột đã liệt kê nhưng vẫn thiếu một tổ hợp nghiệp vụ quan trọng. Cần so sánh bảng với yêu cầu và người hiểu nghiệp vụ, không chỉ kiểm tra hình thức.

## 9. Rút gọn bảng mà không mất ý nghĩa kiểm thử

Khi có nhiều điều kiện, số tổ hợp tăng nhanh. Có thể rút gọn bằng cách gộp các cột có cùng hành động và chỉ khác ở điều kiện không ảnh hưởng tới kết quả.

Ví dụ, nếu một giao dịch đã bị từ chối vì thẻ không hợp lệ, các điều kiện PIN, số dư và hạn mức không ảnh hưởng đến lý do từ chối đầu tiên. Có thể dùng `—` ở các cột đó theo thứ tự ưu tiên đã xác nhận.

Tuy nhiên:

- Không gộp hai cột nếu hành động hoặc kết quả phụ khác nhau.
- Không bỏ một điều kiện chỉ vì nó chưa từng làm thay đổi kết quả trong các test hiện có.
- Không dùng dấu `—` khi điều kiện thực sự cần được đánh giá để bảo đảm an toàn hoặc ghi log.
- Giữ các trường hợp biên và rủi ro cao ngay cả khi bảng có thể rút gọn về mặt logic.
- Ghi rõ tiêu chí rút gọn: cùng hành động, cùng trạng thái sau và cùng kết quả quan sát.

Rút gọn bảng là cách biểu diễn quy tắc gọn hơn; không phải giấy phép giảm phạm vi kiểm thử mà không có phân tích.

## 10. Kết hợp mô hình nguyên nhân-kết quả với các kỹ thuật khác

Mô hình nguyên nhân-kết quả không thay thế các kỹ thuật thiết kế khác. Nó giúp làm rõ logic; những kỹ thuật khác giúp chọn dữ liệu và kiểm tra các khía cạnh bổ sung.

| Kỹ thuật | Cách kết hợp |
|---|---|
| Phân lớp tương đương | Chọn giá trị đại diện cho nguyên nhân có miền dữ liệu nhiều lớp |
| Phân tích giá trị biên | Kiểm tra ngưỡng trong một nguyên nhân, như số dư vừa đủ hoặc số tiền vừa chạm hạn mức |
| Bảng quyết định | Chuyển tổ hợp nguyên nhân-kết quả thành quy tắc và test case |
| Kiểm thử chuyển trạng thái | Bổ sung lịch sử sự kiện khi kết quả phụ thuộc trạng thái tài khoản hoặc giao dịch |
| Kiểm thử hộp trắng | Đối chiếu điều kiện logic trong mô hình với nhánh và biểu thức trong mã |
| Kiểm thử dựa trên rủi ro | Ưu tiên tổ hợp có thể gây mất tiền, sai quyền hoặc thay đổi dữ liệu trái phép |

Ví dụ, C5 `balanceSufficient` có thể được kiểm tra bằng giá trị biên: số dư nhỏ hơn 1 đơn vị tiền, đúng bằng số tiền rút và lớn hơn 1 đơn vị. C6 `dailyLimitAvailable` có thể kết hợp với trạng thái lịch sử giao dịch trong ngày. Cả hai giúp mô hình có dữ liệu cụ thể và test có ý nghĩa hơn.

## 11. Những lỗi thường gặp khi mô hình hóa

**Gộp nhiều điều kiện vào một nguyên nhân quá lớn.** Nếu `amountValid` gộp số tiền dương, đúng mệnh giá và dưới giới hạn, một test thất bại khó xác định quy tắc nào sai. Tách nhỏ khi cần kiểm tra từng điều kiện.

**Nhầm OR bao hàm với XOR.** OR cho phép cả hai điều kiện cùng đúng; XOR yêu cầu đúng duy nhất một. Đọc kỹ quy tắc “hoặc” trong ngôn ngữ nghiệp vụ và xác nhận liệu chọn cả hai có hợp lệ không.

**Coi điều kiện chưa được đánh giá là sai.** Trong luồng có thứ tự, điều kiện sau có thể chưa chạy. Dùng “không áp dụng/chưa đánh giá” khi cần phân biệt với giá trị False.

**Không mô hình hóa ưu tiên lỗi.** Nhiều điều kiện cùng sai có thể dẫn tới nhiều thông báo. Nếu sản phẩm chỉ trả một lý do, thứ tự ưu tiên phải rõ và được kiểm thử.

**Bỏ qua kết quả phụ.** Trả mã lỗi đúng nhưng vẫn ghi nợ hoặc cập nhật trạng thái là lỗi. Xác minh các hành động và bất biến liên quan.

**Tạo bảng đầy đủ nhưng không kiểm tra tổ hợp bất khả thi.** Các cột không thể xảy ra làm bảng khó đọc và có thể tạo test vô nghĩa. Ghi rõ ràng buộc và loại bỏ có căn cứ.

**Rút gọn quá sớm.** Gộp các cột trước khi hiểu từng quy tắc có thể che mất khác biệt. Xây dựng bảng đầy đủ hoặc liệt kê tổ hợp quan trọng trước, sau đó mới rút gọn.

**Sao chép logic từ mã nguồn làm oracle.** Mô hình phải phản ánh quy tắc được xác nhận. Dùng mã để bổ sung góc nhìn cấu trúc, không để một lỗi trong mã trở thành quy tắc nghiệp vụ.

## 12. Checklist rà soát mô hình

Trước khi dùng mô hình để sinh test, hãy kiểm tra:

- Phạm vi chức năng và các giả định đã được nêu rõ chưa?
- Mỗi nguyên nhân có thể đánh giá rõ ràng là đúng hoặc sai không?
- Mỗi kết quả có thể quan sát hoặc xác minh không?
- Quan hệ AND, OR, NOT đã phản ánh đúng câu chữ nghiệp vụ chưa?
- Đã phân biệt OR bao hàm với yêu cầu đúng duy nhất một chưa?
- Các ràng buộc E, I, O, R có được định nghĩa rõ trong tài liệu không?
- Đã phân biệt tổ hợp không thể xảy ra với điều kiện chưa được đánh giá chưa?
- Có kết quả hoặc hành động nào mâu thuẫn không?
- Đã xác định thứ tự ưu tiên khi nhiều điều kiện cùng sai chưa?
- Bảng quyết định có bao phủ mọi quy tắc quan trọng và loại bỏ tổ hợp bất khả thi có căn cứ không?
- Mỗi quy tắc có ít nhất một test và có liên kết truy vết không?
- Test có xác minh trạng thái và tác động phụ, không chỉ phản hồi chính không?

## 13. Tự kiểm tra kiến thức

1. Một hồ sơ yêu cầu có email hoặc số điện thoại, và cho phép khai báo cả hai. Nên dùng OR hay XOR? Vì sao?
2. Một người dùng chỉ được áp dụng ưu đãi sinh viên khi trạng thái sinh viên đã xác minh. Đây là ràng buộc nào?
3. Trong bảng quyết định ATM, nếu thẻ không hợp lệ thì các điều kiện PIN và số dư được đánh dấu `—`. Điều đó có nghĩa chúng sai không?
4. Vì sao biểu thức `NOT (A AND B)` tương đương `(NOT A) OR (NOT B)`?
5. Một giao dịch bị từ chối đúng mã lỗi nhưng tài khoản vẫn bị ghi nợ. Mô hình cần kiểm tra quan hệ nào?
6. Khi nào có thể rút gọn nhiều cột của bảng quyết định thành một quy tắc?

**Gợi ý trả lời:**

1. Dùng OR bao hàm vì ít nhất một phương thức phải có và cả hai cùng đúng vẫn được phép. XOR sẽ loại trường hợp cả hai được khai báo.
2. Requires: nếu chọn ưu đãi thì trạng thái sinh viên phải được xác minh.
3. Không. `—` biểu thị điều kiện không ảnh hưởng đến quy tắc đã được quyết định hoặc chưa cần đánh giá do thứ tự ưu tiên; nó không khẳng định giá trị False.
4. Đây là định luật De Morgan: phủ định của “cả A và B đều đúng” là “ít nhất một trong A hoặc B sai”.
5. Khi giao dịch bị từ chối, không được xuất tiền và không được ghi nợ; cần kiểm tra quan hệ giữa kết quả từ chối và các hành động phụ.
6. Khi các cột khác nhau chỉ ở những điều kiện không ảnh hưởng đến hành động, kết quả và trạng thái sau; việc gộp phải có căn cứ và không bỏ mất rủi ro cần kiểm tra.

## 14. Ghi nhớ khi mô hình hóa nguyên nhân-kết quả

- Nguyên nhân là điều kiện đầu vào; kết quả là đầu ra hoặc hành động có thể quan sát.
- AND yêu cầu mọi điều kiện cùng đúng; OR bao hàm yêu cầu ít nhất một đúng; NOT phủ định điều kiện.
- Exclusive là tối đa một đúng; Inclusive là ít nhất một đúng; One and only one là chính xác một đúng; Requires thể hiện phụ thuộc bắt buộc.
- Ràng buộc giúp loại bỏ tổ hợp bất khả thi và phát hiện mâu thuẫn trong quy tắc.
- Mô hình nguyên nhân-kết quả có thể chuyển thành bảng quyết định và test case có truy vết.
- Phân biệt điều kiện sai với điều kiện chưa được đánh giá; mô hình hóa thứ tự ưu tiên nếu sản phẩm cần một lý do từ chối duy nhất.
- Kiểm tra cả kết quả chính, trạng thái và tác động phụ để bảo đảm tính nhất quán.
