# Phân tích thanh toán thành công trong lúc tiến trình hết hạn đang trả tồn

> **Trọng tâm bài học:** Phân xử khoản thu thành công và tiến trình hết hạn trên đúng lần mua, phiên quyền và phần số lượng để không tạo hai lời hứa giao hàng. **Nguyên tắc cốt lõi:** Tiền thật không tạo thêm quyền hàng, còn giải phóng hàng không xóa nghĩa vụ xử lý tiền; kết quả nhận hoặc dừng phải có một căn cứ hiệu lực duy nhất.

## Mục tiêu học tập

- Phân biệt thời điểm thu, nhận thông báo, hết hiệu lực quyền và chốt nhận hoặc dừng để chọn đúng bằng chứng phân xử.
- Thiết kế ma trận hành vi khi quyền đã chuyển, đang giải phóng, đã trả hoặc đang được khách khác giữ hợp lệ.
- Tính và đối chiếu lượng giữ, lượng xuất, lượng giải phóng, khoản thu và tiền hoàn cho từng nhánh độc lập.
- Đặc tả gửi lại và kết quả chưa rõ mà không tăng tồn, tạo đơn, sử dụng ưu đãi hoặc hoàn tiền lần hai.
- Viết tiêu chí nghiệm thu cho cạnh tranh nhận–hết hạn, tiền muộn và hậu mãi theo đúng quyền lợi đã chốt.

## 1. Hai kết quả đều đúng nhưng không được cùng tạo quyền giao hàng

Một khách đã thanh toán thành công, trong khi công việc hết hạn đang giải phóng số hàng dành cho checkout của họ. Cả hai bên đều có thể mang bằng chứng thật: cổng thanh toán có khoản thu; nguồn giữ hàng có một quyền đã hết hạn. Sai lầm là để mỗi bên tự kết luận “đơn phải được nhận” hoặc “hàng đã trở lại để bán” mà không có một quyết định liên kết chúng.

Bài toán cần giải không phải chọn màn hình nào hiển thị nhanh hơn. Cần xác định, trên đúng lần xác nhận mua và đúng phần số lượng:

- Quyền giữ cũ đã được chuyển thành cam kết theo đơn, hay đã bị chốt hết hạn?
- Sự kiện tiền chỉ đang được tiếp nhận, đã được xác minh là thu thành công, hay mới là ủy quyền có thể thu?
- Tác vụ trả tồn mới được yêu cầu, đã được nguồn có thẩm quyền chấp nhận, hay đã thực sự làm tăng khả dụng?
- Nếu đã thu tiền nhưng không còn quyền hàng, cửa hàng phải phục hồi theo chính sách nào hoặc hoàn lại bao nhiêu?
- Khi cùng bằng chứng đến nhiều lần, vì sao vẫn chỉ có một tác động hàng và một nghĩa vụ tiền?

**Thu tiền thành công là sự thật tài chính; nó không tự tạo thêm một sản phẩm. Hết hạn quyền giữ là sự thật về quyền hàng; nó không làm biến mất tiền đã thu.** Phân tích phải giữ được cả hai sự thật và xác định công việc còn phải làm để bảo vệ khách.

Phạm vi bài là giữ tồn khi mua hàng trên thương mại điện tử, nhất là sản phẩm cuối, yêu cầu gửi lại và hoàn tiền. Không giả định mọi cửa hàng đều chấp nhận đơn ở cùng một mốc. Trước khi áp dụng các quy tắc dưới đây, cần chốt rõ mô hình nhận đơn của chính hệ thống.

## 2. Tách các đối tượng trước khi đặt tên trạng thái

### 2.1. Không dùng một trường “thanh toán/đơn hàng” cho mọi việc

| Đối tượng | Câu hỏi nghiệp vụ nó trả lời | Ví dụ trạng thái hoặc bằng chứng |
| :--- | :--- | :--- |
| Lần xác nhận mua | Khách đã đồng ý mua đúng nội dung nào? | `PI-235`, giỏ v7, tổng 750.000 đồng |
| Quyền giữ tạm | Nguồn nào đang dành bao nhiêu hàng cho lần mua này? | `H-235`, hai áo và một bình, phiên 4 |
| Quyết định nhận hoặc dừng | Cửa hàng có cam kết thực hiện bản xác nhận này không? | `ACCEPTED` hoặc `STOPPED_EXPIRED` |
| Quyền hàng theo đơn | Phần hàng nào bảo vệ nghĩa vụ giao sau khi nhận đơn? | Quyền theo đơn `O-235` liên kết quyền cũ |
| Yêu cầu giải phóng | Phần quyền nào được yêu cầu trả về, dựa trên quyết định gì? | `REL-235`, căn cứ quyết định hết hạn |
| Khoản thu | Có bao nhiêu tiền đã được thu thật? | `CHG-235`, thành công 750.000 đồng |
| Nghĩa vụ hoàn | Cửa hàng phải trả lại bao nhiêu vì không nhận hoặc hủy phần nào? | `RO-235`, 750.000 đồng |
| Lần thử hoàn | Một thao tác chuyển tiền đã đến kết quả nào? | Chờ, thành công, thất bại cuối, chưa rõ |

Một thông báo tiền có thể là bản gửi lại của giao dịch cũ. Một yêu cầu giải phóng có thể được gửi nhiều lần vì mất phản hồi. Không được đếm số thông báo thành số giao dịch hay số tác động tồn.

### 2.2. Chốt ngôn ngữ dùng với khách

“Đã nhận thông tin thanh toán” không phải “đã nhận đơn”. “Đã ghi nhận yêu cầu hoàn” không phải “bạn đã nhận tiền hoàn”. Với mô hình chỉ nhận sau khi có cả tiền và quyền hàng, có thể phân biệt:

| Tình hình đã xác minh | Cách diễn đạt phù hợp | Không được hứa |
| :--- | :--- | :--- |
| Chưa có kết quả tiền cuối, giữ tạm còn hiệu lực | Đang kiểm tra kết quả thanh toán | Đơn chắc chắn được giao |
| Có khoản thu nhưng quyết định nhận chưa rõ | Đã ghi nhận khoản thanh toán, đang đối chiếu đơn | Đã xác nhận giao hàng |
| Quyết định nhận đã chốt và quyền hàng theo đơn có hiệu lực | Đơn đã được chấp nhận theo nội dung xác nhận | Hàng đã giao hoặc đã xuất |
| Quyết định dừng đã chốt, có tiền đã thu | Không thể nhận lần đặt này; đang xử lý khoản tiền đã thu | Đơn được phục hồi chỉ vì có tiền |
| Giao dịch hoàn đã thành công theo nguồn tiền | Khoản hoàn đã được xử lý thành công; thời gian về tài khoản tùy kênh | Một thời hạn về tiền không có căn cứ |

Nếu doanh nghiệp nhận đơn trước khi thu tiền, hợp đồng nhận đơn khác với giả định chính của bài. Khi ấy hết thời hạn giữ tạm không được âm thầm xóa nghĩa vụ giao của một đơn đã được nhận.

## 3. Định nghĩa đồng hồ, ranh giới và bằng chứng có thẩm quyền

### 3.1. Bốn thời điểm thường bị trộn

1. **Thời điểm khoản tiền được nguồn thanh toán ghi nhận:** cho biết sự kiện tài chính xảy ra khi nào theo nguồn đó.
2. **Thời điểm hệ thống cửa hàng nhận thông báo:** phụ thuộc đường truyền, gửi lại và lịch xử lý; không chứng minh thời điểm tiền thật.
3. **Thời điểm quyền giữ hết hiệu lực:** thuộc hợp đồng giữ hàng của nguồn có thẩm quyền.
4. **Thời điểm quyết định nhận/dừng được chốt:** xác định nhánh hiệu lực của lần mua theo mô hình đã công bố.

Không lấy thời gian trên thiết bị khách hoặc đồng hồ đếm ngược trên trang checkout làm căn cứ duy nhất để cấp quyền hàng. Không so hai dấu thời gian từ hai hệ thống rồi tự cho rằng đã có thứ tự toàn cục chính xác.

### 3.2. Một chính sách tham chiếu đủ cụ thể

Trong ca chính của bài, giả định cửa hàng áp dụng quy tắc sau:

- Quyền tạm có hạn đến `D`, theo đồng hồ của nguồn quyết định quyền hàng.
- Chỉ nhận bản mua khi đã xác minh điều kiện tiền và chuyển được **toàn bộ quyền bắt buộc còn hiệu lực** sang quyền theo đơn.
- Với quyền chưa chuyển, điểm kiểm tra `t < D` được coi là còn hiệu lực; từ `t >= D` không được nhận dựa trên quyền cũ.
- Việc bắt đầu đọc hoặc xử lý trước `D` không bảo đảm được nhận. Phải vượt qua cửa chốt có thẩm quyền khi điều kiện vẫn còn đúng.
- Quyết định nhận và quyết định dừng do hết hạn loại trừ nhau đối với cùng một phiên của lần xác nhận mua.
- Khi dừng do hết hạn đã chốt, khoản thu về sau được đối chiếu để hoàn. Ca chính không tự mua lại bằng quyền mới, không tự sửa giỏ và không tự chấp nhận giá mới.

Đây là **chính sách minh họa**, không phải quy tắc mặc định của cổng thanh toán. Một cửa hàng có thể công bố khoảng đệm khác. Khi có khoảng đệm, cần giữ quyền hàng tương ứng trong khoảng đó; không thể vừa cho người khác mua hợp lệ vừa hứa sẽ ưu tiên người trả tiền cũ.

### 3.3. Ngay tại thời điểm biên

Phải có kết quả nghiệm thu cho điểm bằng hạn, không để mỗi nhóm hiểu một cách. Với quy tắc trên, tại `t = D`, quyền tạm chưa chuyển không còn đủ điều kiện để nhận. Nếu quyền đã được chuyển trước đó, `D` không còn là lý do giải phóng quyền theo đơn.

Một thông báo chứng minh tiền đã thu trước `D` nhưng đến sau `D` vẫn không tự phục hồi quyền cũ. Nó có thể chứng minh cửa hàng cần xử lý tiền hoặc rà soát một lỗi tích hợp, không chứng minh hàng còn dành cho khách.

## 4. Chọn một cửa quyết định, không để hai luồng tự kết luận

### 4.1. Hai nhánh kết thúc của quyền cũ

Luồng nghiệp vụ có thể mô tả như sau:

```mermaid
flowchart TD
    E["Khoản thu hoặc yêu cầu hết hạn đến"] --> V["Xác minh lần mua, giao dịch và phiên quyền"]
    V --> K{"Đã có quyết định hiệu lực?"}
    K -- "Đã nhận" --> O["Giữ quyền theo đơn, không nhả vì hạn tạm cũ"]
    K -- "Đã dừng" --> R["Chặn nhận bằng quyền cũ, đối chiếu giải phóng"]
    K -- "Chưa có" --> C{"Tại cửa chốt: tiền hợp lệ và quyền còn hiệu lực?"}
    C -- "Có" --> A["Chốt nhận và chuyển quyền theo đơn"]
    A --> O
    C -- "Không, đã hết hạn" --> S["Chốt dừng loại trừ với chốt nhận"]
    S --> R
    C -- "Quyền còn nhưng chưa đủ điều kiện tiền" --> W["Tiếp tục chờ trong hạn, chưa hứa giao"]
    C -- "Bằng chứng chưa rõ" --> X["Theo dõi ngoại lệ, không hứa giao hoặc tự cộng tồn"]
    R --> L{"Nguồn xác nhận đã giải phóng?"}
    L -- "Chưa rõ" --> X
    L -- "Có" --> N["Trả đúng lượng, bảo vệ quyền khách mới"]
    R --> P{"Có khoản thu thành công của lần đã dừng?"}
    P -- "Có" --> F["Lập một nghĩa vụ hoàn theo khoản thu"]
    P -- "Chưa rõ hoặc không" --> T["Đối chiếu tiền theo hợp đồng nguồn"]
    F --> Q["Giữ hạn mức cho hoàn chờ, tra lại lần cũ khi mất phản hồi"]
    Q --> D["Đóng nghĩa vụ tiền theo kết quả xác minh"]
```

Hai nhánh đối chiếu từ quyết định dừng chạy độc lập: biết đã thu và không còn nghĩa vụ bán thì xử lý tiền, không chờ hồ sơ giải phóng hàng rõ hết mới lập nghĩa vụ hoàn. Ngược lại, hoàn thành công không chứng minh nguồn đã giải phóng; việc hàng chưa rõ vẫn cần theo dõi riêng.

Không cần bắt BA chọn một công nghệ khóa cụ thể. Cần đặc tả kết quả bắt buộc: **không có hai quyết định hiệu lực trái nhau cho cùng phạm vi**, kể cả khi hai công việc đọc cùng một trạng thái cũ.

Nếu nguồn quyền và nguồn quyết định nhận nằm ở các hệ thống khác nhau, đội thiết kế phải chứng minh được cơ chế giữ chỗ, xác nhận quyền, nhận biết phiên và phục hồi khi mất phản hồi. Một chuỗi gọi tuần tự “kiểm tồn rồi nhận đơn” không tự chứng minh được tính loại trừ.

### 4.2. Đọc thấy còn giữ không đủ để nhận

Ví dụ luồng thanh toán đã đọc `H-235` là còn hiệu lực. Trước khi nó chốt nhận, luồng hết hạn đã chốt dừng. Nếu luồng thanh toán vẫn dùng kết quả đọc cũ để chuyển đơn thành xác nhận, hai luồng đã tạo hai lời hứa mâu thuẫn.

Đặc tả cần nêu rõ:

- Quyết định dựa trên phiên quyền và phiên lần mua nào.
- Điều kiện phải kiểm lại tại điểm chốt.
- Kết quả khi phiên nền đã thay đổi.
- Kết quả khi đối tác chưa trả lời hoặc bằng chứng chưa đầy đủ.
- Ai có quyền điều chỉnh và điều chỉnh tạo dấu vết nào.

Một yêu cầu thất bại điều kiện nền phải quay về đối chiếu kết quả đã chốt, không tự đổi mã thao tác để thử cấp lại cùng quyền cũ.

### 4.3. Đang giải phóng chưa có nghĩa đã bán được

Phân biệt ba mốc:

| Mốc | Ý nghĩa | Ảnh hưởng khả dụng |
| :--- | :--- | :--- |
| Đã phát yêu cầu giải phóng | Cửa hàng muốn nguồn trả đúng phần giữ | Chưa đủ căn cứ tăng |
| Nguồn đã chấp nhận giải phóng nhưng phản hồi mất | Có thể đã có tác động, cửa hàng chưa biết chắc | Phải truy vấn hoặc đối chiếu nguồn, không tự cộng |
| Nguồn xác nhận phần quyền đã giải phóng | Quyền cũ đã hết trên đúng nguồn và số lượng | Tăng đúng phần không còn bị ràng buộc theo mô hình nguồn |

Trong lúc chưa rõ, không được vừa bảo vệ khả năng nhận bằng quyền cũ vừa cho rằng phần đó đã tự do để cấp cho người khác. Nếu nguồn đã cấp quyền mới cho người khác, đó là bằng chứng phải tôn trọng, không được lấy tiền đến muộn để thu hồi quyền hợp lệ của họ.

## 5. Ma trận phân xử thanh toán và hết hạn

Để tránh hàng chục tên trạng thái thiếu ý nghĩa, viết ma trận theo **quyết định hiệu lực**, **quyền hàng** và **tiền thật**.

| Quyết định đã biết | Bằng chứng hàng | Bằng chứng tiền | Hành vi bắt buộc |
| :--- | :--- | :--- | :--- |
| Đã nhận | Quyền theo đơn có hiệu lực | Thu thành công | Không giải phóng vì hạn tạm cũ; xử lý giao theo đơn |
| Đã nhận | Nguồn báo đã giải phóng trái quyết định | Thu thành công | Mở ngoại lệ thiếu bảo đảm; chặn hứa mới sai, phục hồi theo quy trình được phép |
| Đã dừng do hết hạn | Giải phóng chưa rõ | Thu thành công | Không nhận bằng quyền cũ; đối chiếu giải phóng và lập nghĩa vụ xử lý tiền |
| Đã dừng do hết hạn | Đã giải phóng, chưa có người mới | Thu thành công | Không mặc nhiên nhận lại; hoàn hoặc phục hồi bằng quyết định/quyền mới theo chính sách |
| Đã dừng do hết hạn | Người khác giữ hợp lệ | Thu thành công | Không lấy hàng của người khác; hoàn khoản thu của lần mua đã dừng |
| Chưa rõ | Quyền còn hiệu lực đã xác minh | Thu thành công | Thử chốt đúng cửa có thẩm quyền; không chỉ nhìn trạng thái cũ |
| Chưa rõ | Quyền đã hết hoặc chưa rõ | Thu thành công | Đối chiếu, không hứa giao; xác định kết quả hoặc đường bù có kiểm soát |
| Chưa nhận | Quyền hết hạn | Chỉ ủy quyền, chưa thu | Xử lý hủy/giải tỏa ủy quyền theo kênh, không gọi đó là hoàn khoản đã thu |
| Đã dừng | Đã giải phóng | Chưa rõ có thu | Theo dõi giao dịch nguồn; không tạo hoàn thật dựa trên phỏng đoán |
| Đã dừng | Đã giải phóng | Xác minh không thu và không còn tiền có thể phát sinh theo hợp đồng | Kết thúc nghĩa vụ tiền của nhánh; giữ dấu vết quyết định |

“Chưa rõ” là tình trạng cần có chủ xử lý, thời hạn đối chiếu và lối thoát. Nó không phải quyền treo mọi khách vô hạn, cũng không phải lý do đánh dấu thất bại cho gọn.

## 6. Bảo toàn số lượng, ưu đãi và tiền trên từng sổ

### 6.1. Bất biến số lượng của một quyền

Với một quyền không nhận thêm lượng, có thể đối chiếu:

```text
Lượng đã cấp = lượng còn hiệu lực + lượng đã dùng để xuất + lượng đã giải phóng
```

Nếu mô hình có chuyển từ giữ tạm sang quyền theo đơn, cần khai báo đó là đổi dạng của cùng nghĩa vụ hay đóng quyền cũ để tạo quyền kế tiếp. Với cùng một quyền chỉ đổi dạng, lượng đó vẫn nằm trong phần còn hiệu lực. Nếu tạo quyền kế tiếp độc lập, phương trình của quyền cũ phải có thêm **lượng đã chuyển đi**; quyền mới nhận lượng ấy làm đầu vào và không được cấp mới thêm lần nữa. Khi tổng hợp nguồn, loại phần chuyển nội bộ để không cộng quyền cha và quyền kế tiếp như hai lượng độc lập đang giữ cùng một áo.

Với một nguồn vật lý đã chọn mô hình không chồng lấn:

```text
Khả dụng = vật lý đủ điều kiện - phần giữ/đã phân bổ có hiệu lực - mức bảo vệ chưa gồm ở các phần trước
```

Khi giải phóng 1, khả dụng chỉ tăng 1 nếu phần đó thực sự không còn bị hạn chế khác. Đếm được 1 hàng cách ly không tạo thêm 1 hàng có thể bán. Giải phóng một quyền đã dùng để xuất không được làm vật lý tăng.

### 6.2. Ưu đãi không chạy theo một tín hiệu tiền đơn lẻ

Hết hạn giữ hàng có thể đi cùng hết hạn giữ lượt mã, nhưng không nên giả định hai tác động hoàn thành đồng thời. Cần đối chiếu riêng:

- Lượt mã tạm nào gắn lần xác nhận mua.
- Lượt đã được chuyển thành sử dụng theo đơn hay chưa.
- Lượt nào đã được trả, còn chờ hoặc chưa rõ.
- Chính sách xử lý khi hàng được phục hồi nhưng lượt mã đã thuộc người khác.

Nếu phục hồi tạo một lần mua mới, không tự dùng mức giá cũ hoặc mã đã hết quyền. Nếu doanh nghiệp muốn bù giá cho khách, đó là chính sách bù được phê duyệt, không phải “máy tính lại giỏ ra thế”.

### 6.3. Đối chiếu tiền theo nghĩa vụ và giao dịch

Đối với lần mua bị dừng, có khoản thu thật 750.000 đồng và không có nghĩa vụ bán được giữ lại:

```text
Nghĩa vụ hoàn đã duyệt = 750.000
Hoàn thành công + hoàn đang chiếm hạn mức ≤ 750.000
Thu ròng thực tế = thu thành công - hoàn thành công
```

Khi hoàn đang chờ 750.000, thu ròng thực tế vẫn là 750.000 nhưng nghĩa vụ còn phải giải quyết đã được nhận diện. Không báo đã hoàn xong. Đồng thời không tạo một lệnh 750.000 độc lập khác vì lần đầu “lâu quá”.

Một lần thử thất bại cuối cùng có thể cho phép lần thử thay thế, nhưng phải giải quyết trạng thái của lần cũ và giữ liên kết cùng nghĩa vụ. Một kết quả chưa rõ chưa đủ căn cứ để thử lại bằng giao dịch mới không kiểm soát.

## 7. Ví dụ hoàn chỉnh: khoản thu đến đúng lúc công việc hết hạn bắt đầu trả tồn

### 7.1. Dữ kiện và chính sách của ca chính

Tình huống sau hoàn toàn là dữ liệu học tập giả định. Không trộn kết quả nhánh A và nhánh B thành một đơn thực tế.

Khách Mai xác nhận `PI-235`, phiên giỏ v7:

| Dòng | Sản phẩm | Số lượng | Giá trước giảm | Giảm đã phân bổ | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: |
| L1 | Áo | 2 | 600.000 | 60.000 | 540.000 |
| L2 | Bình | 1 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | | 3 | 800.000 | 80.000 | 720.000 |

Phí giao là 30.000 đồng cho toàn đơn. Tổng khách xác nhận là **750.000 đồng**. Hai áo có quyền tiền bằng nhau: 270.000 đồng/áo. Ưu đãi 80.000 được giữ tạm cho bản mua này, rồi chuyển sang sử dụng nếu đơn được nhận. Chính sách trả của nhánh được nhận không xét lại ưu đãi phần giữ và không hoàn phí giao.

Tồn ở nguồn A trước và sau giữ cho Mai:

| Mã | Vật lý đạt bán | Giữ cho khách khác | Mức bảo vệ riêng | Giữ tạm cho Mai | Khả dụng |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Áo, trước giữ | 12 | 3 | 1 | 0 | 8 |
| Áo, sau giữ | 12 | 3 | 1 | 2 | 6 |
| Bình, trước giữ | 1 | 0 | 0 | 0 | 1 |
| Bình, sau giữ | 1 | 0 | 0 | 1 | 0 |

Quyền `H-235` có hạn `D`; trong ví dụ đồng hồ quyết định hiển thị `10:10:00`. Đây chỉ là mốc của ca giả định, không dùng đồng hồ khách để phân xử. Cửa hàng chỉ nhận đơn khi điều kiện tiền đã xác minh và toàn bộ phần hàng bắt buộc chuyển được sang quyền theo đơn. Ca chính **không tự phục hồi lần mua đã dừng**. Nếu dừng mà có thu thật, hoàn đủ tiền đã thu cho lần này.

### 7.2. Nhánh A: chốt nhận thắng, tác vụ hết hạn trở thành cũ

| Mốc | Bằng chứng | Kết quả nghiệp vụ đúng |
| :--- | :--- | :--- |
| A1 | Tiền `CHG-235-A` thành công 750.000, liên kết đúng PI-235/v7 | Điều kiện tiền có căn cứ, nhưng vẫn cần cửa quyền hàng |
| A2 | Cửa quyết định chốt nhận khi nguồn xác nhận `t < D`, đúng phiên quyền, chưa dừng | Tạo quyết định nhận; chuyển H-235 sang quyền theo O-235-A |
| A3 | Tác vụ hết hạn đã đọc phiên cũ, sau đó yêu cầu giải phóng H-235 | Từ chối tác động do quyền đã chuyển; trả kết quả hiện tại có liên kết quyết định |
| A4 | Tác vụ hết hạn gửi lại bằng cùng hoặc mã truyền khác | Vẫn không có lượng trả tồn; không làm giảm quyền theo đơn |
| A5 | Kho xuất một áo, sau đó xuất áo còn lại và bình | Dùng đúng quyền theo đơn; giảm vật lý đồng thời giảm phần giữ đã dùng |
| A6 | Mai trả một áo đã giao, kiểm tra đạt và hoàn 270.000 thành công | Nhập hàng đủ điều kiện theo chứng từ trả; không khôi phục H-235 đã kết thúc |

Sau A2, áo vẫn khả dụng 6 và bình vẫn 0. Chuyển giữ sang cam kết không tạo thêm hàng để bán. Sau xuất đủ, áo vật lý còn 10, giữ cho khách khác 3, bảo vệ 1, giữ cho đơn này 0, khả dụng vẫn 6; bình vật lý 0.

Khi nhận trả một áo đạt và nhập bán lại, áo vật lý 11, khả dụng 7. Hàng khách còn giữ trị giá 450.000 đồng, gồm một áo 270.000 và bình 180.000. Thu ròng là `750.000 − 270.000 = 480.000`, bằng hàng khách giữ 450.000 cộng phí 30.000.

**Kết luận nhánh A:** khoản hoàn 270.000 thuộc hậu mãi của đơn đã nhận, không phải khoản hoàn toàn bộ vì hết hạn. Không được cộng nó với nhánh B dưới đây.

### 7.3. Nhánh B: hết hạn thắng, tiền không lấy lại được bình của người khác

| Mốc | Bằng chứng | Kết quả nghiệp vụ đúng |
| :--- | :--- | :--- |
| B1 | Tại nguồn có thẩm quyền, H-235 chưa chuyển khi `t >= D` | Chốt dừng PI-235 do hết hạn; chặn nhận bằng H-235 cũ |
| B2 | Phát REL-235-B cho 2 áo và 1 bình còn giữ | Đang yêu cầu giải phóng; chưa tự cộng khả dụng ở bản đối chiếu |
| B3 | Nguồn đã giải phóng nhưng phản hồi lần đầu mất | Cần tra lại cùng tác động; không gửi lệnh “cộng kho” mới |
| B4 | Nguồn xác nhận giải phóng đủ 2 áo và 1 bình | Áo khả dụng 8; bình khả dụng 1; vật lý không đổi |
| B5 | Khách Nam giữ bình bằng quyền H-N-01 hợp lệ | Bình khả dụng trở lại 0; quyền của Nam phải được bảo vệ |
| B6 | Nhận bằng chứng CHG-235-B thu thành công 750.000 của Mai | Ghi nhận tiền; giữ PI-235 ở kết quả dừng, lập nghĩa vụ hoàn 750.000 |
| B7 | Gửi lại cùng thông báo thu hoặc một thông báo khác cùng giao dịch | Không tạo thêm khoản thu nội bộ hoặc nghĩa vụ hoàn mới |
| B8 | Lần hoàn RF-235-B đang chờ rồi thành công 750.000 | Thu ròng của Mai từ 750.000 về 0 khi thành công, không tác động quyền của Nam |

Nếu nguồn tiền nói khoản thu đã xảy ra ngay trước `D`, nhưng thông báo chỉ tới ở B6, kết quả hàng vẫn phải dựa trên quyết định và quyền hiệu lực. Ca này đã công bố chỉ nhận khi cửa chuyển quyền thành công, không ưu tiên hồi tố theo giờ nguồn tiền.

Bảng đối chiếu cuối nhánh B:

| Phạm vi | Kết quả cuối | Bằng chứng cần truy được |
| :--- | :--- | :--- |
| PI-235/v7 | Dừng do hết hạn, không nhận đơn bán mới | Quyết định dừng và phiên quyền bị đóng |
| Áo của Mai | Đã giải phóng 2, không xuất | REL-235-B và kết quả nguồn |
| Bình của Mai | Đã giải phóng 1, không xuất | Cùng tác động, đúng dòng và nguồn |
| Bình của Nam | Một quyền giữ 1 còn hiệu lực | H-N-01, độc lập với khoản thu của Mai |
| Ưu đãi của Mai | Lượt tạm được trả đúng một lần | Tác động trả quyền ưu đãi riêng |
| Tiền của Mai | Thu 750.000; hoàn thành công 750.000; ròng 0 | Khoản thu, nghĩa vụ hoàn, lần hoàn thành công |

### 7.4. Các lựa chọn thiết kế cần giải thích khi bàn giao

1. **Tách tiền khỏi quyết định nhận:** tiền thật không bị bỏ qua, nhưng cũng không trở thành quyền tước hàng của Nam.
2. **Đóng khả năng nhận bằng quyền cũ trước khi trả về nguồn:** khi PI-235 đã dừng, luồng tiền không thể dùng phần giữ còn đang giải phóng để lách qua quyết định.
3. **Giải phóng bằng danh tính tác động và lượng nguồn:** mất phản hồi ở B3 không tạo lần trả tồn thứ hai; bản gửi lại chỉ phục hồi kết quả tác động cũ.
4. **Giữ quyền tiền theo dòng của đơn được nhận:** nhánh A hoàn một áo theo 270.000 đã chốt, không dùng giá 300.000 hoặc tiền bình của nhánh khác.

Những lựa chọn trên không bắt buộc một cách triển khai kỹ thuật, nhưng bắt buộc đội thiết kế chứng minh kết quả dưới cạnh tranh và mất thông điệp.

## 8. Khi “đang trả tồn” chưa có kết quả: chờ có giới hạn và đối chiếu đúng nguồn

Không phải tình huống nào cũng đi ngay tới A hoặc B với đầy đủ dữ liệu. Bản ghi cục bộ có thể nói đã dừng nhưng nguồn giữ chưa có phản hồi; hoặc nguồn báo đã chuyển quyền nhưng quyết định nhận ở cửa hàng chưa hiện.

Quy trình đối chiếu nên có các bước:

1. Khóa phạm vi xem xét bằng danh tính lần mua, phiên giỏ và quyền liên quan. Không gộp hai lần mua của cùng khách chỉ vì cùng giỏ.
2. Đọc quyết định nhận/dừng đã chốt từ nguồn được chỉ định, không dựa vào cache màn hình.
3. Tra quyền và tác động nguồn theo tham chiếu có sẵn: chuyển quyền, giải phóng, xuất hoặc quyền kế tiếp.
4. Xác minh khoản thu theo giao dịch và tài khoản/kênh đúng. Không coi ảnh chụp khách gửi là kết quả đối soát cuối.
5. Đối chiếu ưu đãi và tiền như các sổ độc lập; ghi rõ phần nào đã biết, phần nào chưa biết.
6. Chọn kết quả có căn cứ: tiếp tục đơn đã nhận; tiếp tục dọn quyền của lần đã dừng; hoặc mở ngoại lệ khi hai nguồn mâu thuẫn.
7. Giao trách nhiệm và hạn xử lý. Hết hạn xử lý nội bộ không được tự biến một lần hoàn chưa rõ thành thất bại cuối.

Nếu đã dừng nhưng nguồn phát hiện vẫn còn giữ cũ, cần giải phóng đúng phạm vi. Không nên giữ hàng vô hạn chỉ vì còn nghĩa vụ hoàn, trừ khi có chính sách riêng được xác định. Nghĩa vụ tiền không phải quyền hàng.

Nếu đã nhận nhưng nguồn báo đã trả tồn và người khác giữ hợp lệ, phải coi đó là vi phạm bảo đảm cần giải quyết. Không xóa quyết định nhận hoặc sửa lịch sử để làm báo cáo sạch. Có thể tìm nguồn thay, xin khách đổi phương án hoặc hủy theo thẩm quyền, đồng thời bảo vệ các khách khác khỏi lời hứa chồng lấn.

## 9. Gửi lại, sự kiện đến muộn và các cạnh tranh ba bên

### 9.1. Bản gửi lại của ai?

| Loại gửi lại | Phải nhận diện bằng | Không được tạo thêm |
| :--- | :--- | :--- |
| Khách bấm xác nhận lại | Danh tính lần mua và nội dung đã xác nhận | Đơn, giữ hàng, sử dụng mã, khởi tạo thu |
| Nguồn tiền gửi nhiều thông báo | Giao dịch nguồn và loại tác động | Tiền đã thu, nghĩa vụ hoàn |
| Công việc hết hạn gửi lại | Quyền, phiên/căn cứ và phần cần giải phóng | Lượng trả nguồn |
| Cửa hàng thử lấy kết quả hoàn | Nghĩa vụ và giao dịch/lần thử | Khoản hoàn độc lập |
| Tác vụ hết hạn cũ chạy sau gia hạn | Phiên quyền và hạn hiệu lực | Giải phóng quyền đã gia hạn hợp lệ |

Khóa thông báo đơn thuần không đủ nếu đối tác sinh hai thông báo khác nhau cho cùng một giao dịch. Ngược lại, hai khoản thu thật khác nhau không được gộp chỉ vì cùng số tiền. Phải có ca xử lý khoản thu thừa của cùng một lần mua.

### 9.2. Chấp nhận, hết hạn và gia hạn cùng xuất hiện

Gia hạn là một quyết định riêng có điều kiện, không phải quyền kéo dài tự động vì “khách đang thanh toán”. Nếu gia hạn đã chốt, công việc dọn phiên cũ không được trả hàng. Nếu hết hạn đã chốt trước, gia hạn cũ không tự làm sống lại quyền.

Cần nghiệm thu từng kết quả hiệu lực, không chỉ thử một thứ tự chạy thuận lợi:

- Gia hạn thắng: dùng hạn/phiên mới, rồi nhận hoặc hết hạn theo phiên đó.
- Nhận thắng: quyền đã theo đơn; hạn giữ tạm không còn giải phóng nó.
- Hết hạn thắng: không nhận hay gia hạn quyền cũ; tiền đến sau vào đường xử lý tiền.

### 9.3. Hủy và xuất sau khi nhận

Khi nhánh A đã có đơn, cạnh tranh hủy–xuất là bài toán mới trên phần số lượng chưa xuất. Không để công việc hết hạn checkout quay lại tham gia. Hủy được một áo thì chỉ giải phóng phần quyền chưa dùng của áo đó và tính nghĩa vụ hoàn theo chính sách; không trả cả quyền gốc đã có phần xuất.

Một đơn tách giao phải giữ được lịch sử phần đã xuất. “Đã hủy” ở một phần không có nghĩa toàn bộ đơn chưa giao. Mọi kiểm tra cần nói rõ dòng, lượng và nguồn.

## 10. Những ngoại lệ phải có chính sách, không xử lý bằng suy đoán

| Ngoại lệ | Câu hỏi BA cần chốt | Cách xử lý tránh làm mất quyền lợi |
| :--- | :--- | :--- |
| Nhiều dòng giữ ở nhiều nguồn, chỉ một nguồn hết hạn | Cho phép mua một phần không? Khách đồng ý nội dung nào? | Không tự chốt giỏ rút gọn; tính lại giá/ưu đãi/phí và lấy xác nhận nếu thay đổi |
| Quyền hàng còn nhưng lượt mã đã hết | Có được bù ưu đãi không, ai duyệt? | Không hứa giá cũ từ bằng chứng hàng đơn lẻ |
| Một đơn đã nhận nhưng khoản thu bị đảo hoặc đính chính | Cửa giao và quyền thu lại là gì? | Tách đính chính tiền khỏi việc tự giải phóng hàng đã xuất |
| Thu hai lần thật cho một lần mua | Khoản nào đáp ứng nghĩa vụ, khoản nào thừa? | Một đơn; đối chiếu và xử lý tiền thừa, không coi hai khoản thu là hai ý định mua |
| Chỉ ủy quyền thành công | Chính sách nhận cần thu hay cho phép ủy quyền? | Hủy/giải tỏa hoặc thu theo đúng mô hình; không hoàn một khoản chưa thu |
| Hàng cũ được tìm thấy sau khi đã hoàn | Khách có muốn mua lại không? | Không tự phục hồi đơn đã dừng hoặc thu lại tiền |
| Khách khác hủy quyền vừa giành được | Có phục hồi yêu cầu cũ hay cần mua mới? | Cấp quyền mới theo chính sách; không sửa lịch sử nhánh hết hạn |
| Nguồn giữ mất kết nối | Khi nào được nhận, chờ, hoặc từ chối? | Không dùng số tồn cache để cam kết sản phẩm cuối không có quyền |
| Hàng trả về sau hoàn tiền | Cần kiểm tra chất lượng ra sao? | Tồn bán chỉ tăng khi có bằng chứng đủ điều kiện, không tăng theo trạng thái hoàn |

Đặc biệt, một giải pháp “cứ ưu tiên người đã trả tiền” không đầy đủ nếu có hai người đều đã trả. Phải có quy tắc quyền hàng và quy trình tiền cho người không được nhận, thay vì lấy thứ tự phản hồi của cổng làm trọng tài ngầm.

## 11. Bản bàn giao nghiệp vụ phải để vận hành và kiểm thử truy được

Một hồ sơ nên chỉ ra được cả **quyết định ban đầu** và **tình hình hiện tại**. Phản hồi cho bản gửi lại có thể nhắc kết quả nhận/dừng bất biến, nhưng không được báo một khoản hoàn đã thành công nếu hiện vẫn chờ.

Danh mục dữ liệu tối thiểu để trao đổi giữa các nhóm:

| Nhóm dữ liệu | Nội dung cần có | Mục đích |
| :--- | :--- | :--- |
| Xác nhận mua | Mã lần mua, chủ thể/phạm vi, phiên giỏ, nội dung tiền và ưu đãi đã đồng ý | Phân biệt gửi lại, xung đột và mua mới |
| Quyền hàng | Mã, phiên, hạn, nguồn, dòng, phần lượng, dạng tạm/theo đơn | Chứng minh đúng phần có thể chuyển hoặc trả |
| Quyết định | Mã nhận/dừng, thời điểm có thẩm quyền, chính sách, căn cứ và phiên nền | Phân xử cạnh tranh, tránh quyết định trái nhau |
| Giải phóng | Danh tính tác động, căn cứ, lượng yêu cầu/đã trả/chưa rõ theo nguồn | Phục hồi phản hồi mà không cộng tồn mới |
| Thanh toán | Giao dịch nguồn, tiền tệ, khoản thu thực tế, trạng thái đã xác minh | Không suy từ màn hình hoặc số thông báo |
| Hoàn | Nghĩa vụ, lý do, liên kết khoản thu/dòng, lần thử, số đang giữ hạn mức/thành công | Không hoàn trùng và không lẫn quyền với kết quả |
| Ngoại lệ | Mâu thuẫn nào, nguồn nào, ai xử lý, hạn theo dõi, quyết định điều chỉnh | Không giấu hồ sơ chưa đối chiếu xong |

Không cần đưa số thẻ, thông tin đăng nhập hoặc toàn bộ dữ liệu cá nhân vào hồ sơ cạnh tranh. Người xử lý cần tham chiếu giao dịch và quyền phù hợp, không cần bí mật thanh toán.

Ví dụ mô tả ngắn của nhánh B có thể bàn giao:

> PI-235/v7 dừng do hết hạn theo quyết định STOP-235-B. REL-235-B đã trả 2 áo và 1 bình, không xuất hàng; H-N-01 đang bảo vệ bình cho Nam. CHG-235-B thu 750.000 thành công; RO-235-B có nghĩa vụ hoàn đủ 750.000. RF-235-B đã thành công, thu ròng 0. Các lần nhận lại thông báo không tạo thêm lượng giải phóng hoặc khoản hoàn. Không có đơn bán được nhận cho Mai ở nhánh này.

Bản tóm tắt chỉ có giá trị khi từng khẳng định truy được về nguồn. Một ảnh chụp trạng thái đầu đơn không thay thế được chuỗi bằng chứng đó.

## 12. Tiêu chí nghiệm thu theo tình huống cạnh tranh

Các tiêu chí sau dùng chính sách tham chiếu ở mục 3. Đội kiểm thử phải kiểm tra lượng, quyền, tiền và kết quả gửi lại, không chỉ kiểm tra nhãn cuối.

1. **Nhận trước hạn:** Cho trước quyền và tiền hợp lệ, khi cửa chốt nhận thành công trước D, thì tồn đang giữ chỉ đổi dạng, không làm khả dụng tăng.
2. **Hết hạn cũ sau nhận:** Cho trước quyền đã chuyển theo đơn, khi tác vụ dọn phiên cũ tới, thì không giải phóng phần đó và trả được căn cứ đã chuyển.
3. **Hết hạn thắng:** Cho trước chưa có nhận hiệu lực, khi dừng do hết hạn đã chốt, thì mọi lần nhận bằng quyền cũ bị chặn dù dữ liệu đọc trước đó nói còn giữ.
4. **Điểm bằng hạn:** Cho trước quyền chưa chuyển, khi nguồn quyết định xác định t bằng D, thì quyền không đạt điều kiện t < D.
5. **Tiền sớm, thông báo muộn:** Cho trước khoản thu có giờ nguồn trước D nhưng quyết định dừng đã chốt, khi thông báo đến, thì không lấy lại hàng của người khác; ghi nhận và xử lý tiền đúng chính sách.
6. **Giải phóng chưa rõ:** Cho trước REL đã gửi nhưng chưa biết kết quả, khi đọc số khả dụng tại cửa hàng, thì không tự cộng phần chưa có bằng chứng; hồ sơ được đối chiếu theo tác động cũ.
7. **Giải phóng lặp:** Cho trước nguồn đã trả 2 áo và 1 bình, khi gửi lại REL hoặc nhận phản hồi lặp, thì tổng lượng giải phóng vẫn 2 áo và 1 bình.
8. **Khách mới giữ sau giải phóng:** Cho trước Nam giữ bình hợp lệ, khi tiền của Mai đến muộn, thì quyền của Nam không bị thu hồi ngầm.
9. **Thông báo thu lặp:** Cho trước một khoản thu 750.000 đã ghi nhận, khi cùng giao dịch được thông báo lại, thì tổng thu và nghĩa vụ hoàn không tăng.
10. **Hai khoản thu thật:** Cho trước hai giao dịch thu khác nhau cho cùng PI, khi đối chiếu, thì không tạo đơn thứ hai; tiền thừa có xử lý và liên kết riêng.
11. **Hoàn chờ:** Cho trước nghĩa vụ 750.000 đang có lệnh chờ đủ 750.000, khi có thao tác xử lý lại, thì không có lệnh độc lập làm tổng chiếm hạn mức vượt quyền.
12. **Hoàn thất bại cuối:** Cho trước thất bại đã xác minh và hạn mức cũ được giải quyết đúng, khi thử thay thế, thì giữ cùng nghĩa vụ, không cộng hai lần khi thông báo cũ lặp.
13. **Ủy quyền không phải thu:** Cho trước chưa capture, khi hết quyền hàng, thì không ghi hoàn thành công một khoản thu không tồn tại; đường giải tỏa bám kênh tiền.
14. **Giỏ rút gọn:** Cho trước một nguồn không còn đủ, khi đề nghị mua phần còn lại làm thay tổng hoặc quyền mã, thì không tự nhận nội dung khách chưa đồng ý.
15. **Hậu mãi nhánh A:** Cho trước một áo được trả đủ điều kiện, khi hoàn một phần, thì dùng 270.000 từ phân bổ gốc và không kích hoạt giải phóng H-235 lần nữa.
16. **Mâu thuẫn nguồn:** Cho trước đã có nhận hiệu lực nhưng nguồn báo đã trả quyền, khi phát hiện, thì mở ngoại lệ và xử lý bảo đảm giao; không sửa lịch sử để giả rằng chưa từng nhận.

Các ca đối nghịch cần được dựng độc lập từ cùng điều kiện đầu. Không chạy nhánh A rồi lấy số dư của nó làm điều kiện đầu của nhánh B.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Thấy `payment_success` là xác nhận đơn ngay | Một bình có hai khách được hứa giao | Kiểm quyết định và chuyển quyền tại cửa có thẩm quyền |
| Tác vụ hết hạn chỉ nhìn hạn cũ | Trả hàng đã chuyển theo đơn | Kiểm dạng quyền, phiên và quyết định đã chốt trước tác động |
| Đồng hồ checkout bằng 0 là cộng tồn | Cộng trước khi nguồn trả thật | Tách chỉ dẫn giao diện khỏi bằng chứng giải phóng nguồn |
| Tiền có giờ nguồn sớm hơn nên phục hồi hồi tố | Lấy quyền hợp lệ của khách mới | Áp dụng chính sách nhận đã công bố, xử lý tiền riêng |
| Mất phản hồi giải phóng thì gửi “cộng lại” mã mới | Tồn ảo tăng hai lần | Tra/phát lại cùng tác động và kiểm giới hạn theo quyền |
| Nhận và dừng mỗi luồng tự ghi một trường | Lịch sử có hai quyết định hiệu lực trái nhau | Chốt một kết quả loại trừ theo đúng phiên và phạm vi |
| Hoàn đang chờ bị coi là thất bại | Hai lệnh cùng dùng một nghĩa vụ | Giữ hạn mức cho trạng thái chờ/chưa rõ, đối chiếu trước thay thế |
| Trả ưu đãi cùng lúc với tồn chỉ bằng suy luận | Lượt mã bị trả hoặc trừ trùng | Có sổ tác động ưu đãi độc lập, liên kết cùng lần mua |
| Gộp ủy quyền và thu thành công | Báo đã hoàn tiền dù chưa thu hoặc thu lại sai | Định nghĩa trạng thái tiền theo kênh và điều kiện nhận |
| Hết hạn toàn đơn dù chỉ một phần không đủ | Mất phần đã giao hoặc giải phóng quá lượng | Đặc tả theo dòng, phần nhu cầu, nguồn và nhóm phụ thuộc |
| Sửa giá hiện tại rồi hoàn áo | Hoàn sai quyền đã chốt | Dùng tiền thực trả và phân bổ gốc của nhánh đơn đã nhận |
| Đóng hồ sơ chỉ vì nhãn dừng | Khách còn mất tiền, quyền nguồn còn treo | Đóng từng nghĩa vụ hàng/ưu đãi/tiền theo bằng chứng tương ứng |

## Bài thực hành

Bốn bài dưới đây có dữ kiện riêng. Không cộng các số tiền hoặc lượng giữa chúng và không suy chính sách còn thiếu từ ca chính.

### Bài 1. Tác vụ dọn dùng một phiên cũ

**Đầu vào:** Quyền H1 giữ 1 sản phẩm có hạn D. Nguồn quyết định xác nhận chuyển sang quyền theo đơn O1 trước D, trên đúng phiên. Kho chưa xuất. Sau D, một tác vụ đọc từ trước khi chuyển gửi lệnh giải phóng H1. Nguồn vật lý có 4 sản phẩm, 1 sản phẩm được giữ cho O1, không có ràng buộc khác.

**Yêu cầu:** Nêu kết quả giải phóng, số khả dụng, bằng chứng phải trả cho tác vụ cũ và hành vi nếu tác vụ gửi lại. Vì sao chưa xuất không có nghĩa được giải phóng do hạn checkout?

<details>
<summary>Tự đối chiếu bài 1</summary>

Quyền đã chuyển theo O1 nên lệnh dọn dựa trên phiên tạm cũ không có quyền trả sản phẩm đó. Khả dụng là 4 − 1 = 3, không phải 4. Kết quả nên chỉ được quyết định chuyển và tham chiếu quyền theo đơn để giải thích vì sao không giải phóng, thay vì báo chung “lỗi không rõ”. Gửi lại không thay đổi kết quả hay số lượng. Chưa xuất chỉ nói hàng còn vật lý; nó vẫn đang bảo vệ cam kết giao và chỉ được giải phóng theo quy trình hủy/đổi của đơn hoặc quyết định hợp lệ khác.

</details>

### Bài 2. Đã thu nhưng sản phẩm cuối đã chuyển cho người khác

**Đầu vào:** PI2 đặt 1 sản phẩm giá đã xác nhận 400.000 và phí 20.000, tổng 420.000. Quyền tạm hết hạn; quyết định dừng và giải phóng 1 đã được nguồn xác nhận. Khách mới có quyền H3 hợp lệ cho sản phẩm cuối. Sau đó có bằng chứng thu 420.000 của PI2. Chính sách không tự phục hồi lần mua đã dừng. Lệnh hoàn RF2 cho 420.000 đang chờ; hai thông báo thu lặp đến tiếp.

**Yêu cầu:** Chốt kết quả đơn và quyền H3; tính thu, hoàn thành công, tiền đang chờ hoàn và thu ròng thực tế ở hiện tại. Nêu hành vi đối với hai thông báo lặp và khi RF2 thành công.

<details>
<summary>Tự đối chiếu bài 2</summary>

PI2 vẫn dừng, không có đơn mới được nhận; H3 không bị thu hồi. Tổng thu thật của PI2 là 420.000, hoàn thành công hiện là 0, tiền đang xử lý theo nghĩa vụ là 420.000; thu ròng thực tế hiện vẫn 420.000. Hai thông báo cùng giao dịch không tăng thu, không tạo thêm nghĩa vụ hoặc lệnh hoàn. Khi RF2 thành công, hoàn thành công là 420.000, chờ bằng 0 và thu ròng về 0. Cần phân biệt số ròng thực tế với cam kết đang hoàn để không báo khách đã nhận lại tiền quá sớm.

</details>

### Bài 3. Ba nguồn bằng chứng không cùng rõ

**Đầu vào:** PI3 mua 2 sản phẩm, giữ H4-A lượng 1 tại A và H4-B lượng 1 tại B. Một nhóm phụ thuộc bắt buộc mua đủ cả hai, tổng 650.000. Quyết định dừng do hết hạn đã chốt. A xác nhận giải phóng 1; B chưa rõ vì mất phản hồi. Nguồn tiền xác nhận thu 650.000 thành công. Hệ thống cửa hàng đang muốn tăng khả dụng ở cả A và B rồi báo không thu được tiền để đóng hồ sơ.

**Yêu cầu:** Chỉ ra các khẳng định sai. Lập danh sách công việc còn mở theo hàng và tiền; xác định điều kiện đóng từng việc. Có được nhận riêng sản phẩm A hoặc tạo lệnh trả B mới không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Chỉ A có bằng chứng giải phóng; B chưa rõ nên không được tự cộng ở bản tính cửa hàng hoặc tạo tác động mới không nhận diện được kết quả cũ. Nguồn tiền đã thu 650.000, vì vậy báo không thu là sai. Phải đối chiếu H4-B và tác động giải phóng gốc với nguồn B, hoàn tất dọn đúng lượng nếu cần; đồng thời lập và xử lý nghĩa vụ hoàn 650.000 vì lần mua đã dừng và không giữ nghĩa vụ bán nào. Đóng việc hàng B khi quyền cũ đã được xử lý xác minh; đóng nghĩa vụ tiền khi kết quả chuyển trả đã giải quyết đầy đủ. Không tự nhận A: khách đã xác nhận nhóm mua đủ, và ca đã dừng. Phục hồi hoặc mua phần khác cần quy trình/chấp thuận mới theo chính sách, không tự lách qua kết quả cũ.

</details>

### Bài 4. Bàn giao hai kết quả cạnh tranh và hậu mãi đúng nhánh

**Đầu vào:** PI4 gồm 2 áo giá gốc 250.000/áo và 1 túi 300.000; giảm cấp đơn 80.000 được phân bổ 50.000 cho hai áo, 30.000 cho túi; phí 30.000. Mỗi áo có phần giảm bằng nhau. Có một quyền giữ toàn bộ giỏ, trong đó túi là món cuối. Chính sách chỉ nhận khi có thu xác minh và chuyển đủ quyền trước hạn; nếu dừng thì không tự phục hồi. Xét độc lập:

- Nhánh R: chuyển quyền theo đơn thắng; thu đủ; sau giao đủ khách trả 1 áo, đủ điều kiện hoàn theo phân bổ gốc, không hoàn phí hoặc xét lại ưu đãi.
- Nhánh E: dừng hết hạn thắng; giải phóng đủ; túi đã có khách khác giữ; khoản thu đủ đến muộn và chưa có lệnh hoàn nào.

**Yêu cầu:** Tính tổng tiền, quyền hoàn và thu ròng khi nghĩa vụ hoàn của mỗi nhánh hoàn thành. Viết bốn tiêu chí Given–When–Then cho dọn cũ, tiền muộn, giải phóng gửi lại và hoàn chờ. Nêu ba tham chiếu bắt buộc để vận hành truy được kết quả.

<details>
<summary>Tự đối chiếu bài 4</summary>

Giá hàng gốc 800.000, sau giảm 720.000, tổng thanh toán 750.000. Mỗi áo thực trả 250.000 − 25.000 = 225.000; túi thực trả 270.000.

| Nhánh độc lập | Được nhận? | Nghĩa vụ hoàn | Thu ròng sau hoàn thành |
| :--- | :--- | ---: | ---: |
| R | Có, theo quyết định chuyển quyền thắng | 225.000 cho áo trả | 525.000 |
| E | Không, dừng do hết hạn | 750.000 toàn khoản thu | 0 |

Ở R, khách giữ áo 225.000 và túi 270.000, cộng phí 30.000 bằng 525.000. Ở E, không cộng khoản 225.000 của R vì không có hậu mãi của đơn đã giao.

Bốn tiêu chí có thể viết:

1. Cho trước R đã chuyển quyền, khi tác vụ hết hạn phiên cũ yêu cầu nhả, thì không có lượng giải phóng và kết quả chỉ ra quyền theo đơn.
2. Cho trước E đã dừng và túi thuộc quyền khách khác, khi thu 750.000 được xác minh, thì không phục hồi quyền cũ, ghi nghĩa vụ hoàn 750.000.
3. Cho trước E đã giải phóng đủ, khi phát lại cùng tác động, thì lượng đã trả không tăng và không thay quyền khách mới.
4. Cho trước lệnh hoàn đã dùng toàn hạn mức nghĩa vụ nhưng chưa rõ kết quả, khi vận hành xử lý lại, thì phải đối chiếu lần cũ, không tạo lệnh độc lập làm vượt nghĩa vụ.

Ít nhất cần tham chiếu lần mua/phiên giỏ; quyết định nhận/dừng cùng quyền và tác động nguồn; khoản thu–nghĩa vụ–lần hoàn. Với R còn cần dòng/đơn vị trả và phân bổ gốc. Mã đơn một mình không chứng minh được tất cả các khẳng định trên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giờ thu ở nguồn thanh toán sớm hơn hạn giữ không tự chứng minh rằng đơn đã được nhận hợp lệ?
2. “Đã yêu cầu giải phóng” và “đã giải phóng” khác nhau ở bằng chứng và số khả dụng như thế nào?
3. Quyền tạm đã chuyển sang quyền theo đơn nhưng kho chưa xuất: tại sao tác vụ hết hạn checkout cũ vẫn không được nhả hàng?
4. Vì sao phải phân biệt hai thông báo của cùng giao dịch với hai khoản thu thật bằng nhau?
5. Khi hoàn toàn bộ đang chờ, vì sao thu ròng thực tế vẫn có thể bằng khoản thu ban đầu nhưng không còn dư địa tạo một lệnh hoàn độc lập cùng số tiền?
6. Nếu đã nhận nhưng nguồn lại xác nhận hàng được giải phóng cho người khác, có được sửa quyết định nhận thành dừng để xóa mâu thuẫn không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Giờ thu mô tả sự thật tài chính ở một nguồn, còn nhận đơn cần chốt theo chính sách và chuyển quyền hàng còn hiệu lực. Thông báo tới muộn không đảo quyết định dừng đã chốt hoặc tước quyền hợp lệ của khách mới; khoản thu vẫn phải được xử lý đầy đủ.
2. Yêu cầu chỉ thể hiện ý định trả phần giữ. Cần kết quả có thẩm quyền trên đúng tác động, nguồn và lượng mới xác nhận phần quyền đã hết; mất phản hồi phải đối chiếu, không tự cộng khả dụng tại cửa hàng.
3. Chuyển quyền đã đổi căn cứ giữ từ checkout sang nghĩa vụ giao của đơn. Chưa xuất chỉ nói hàng còn vật lý, không làm mất cam kết; hủy hoặc thay đổi đơn phải qua luồng có quyền riêng, không qua đồng hồ tạm cũ.
4. Cùng giao dịch có nhiều thông báo vẫn là một tác động tiền, nên không tăng thu hay nghĩa vụ hoàn. Hai giao dịch thu thật khác nhau là hai sự thật tài chính cần đối chiếu khoản thừa, không được bỏ một khoản chỉ vì chúng trùng số tiền hoặc cùng lần mua.
5. Thu ròng thực tế chỉ trừ khoản hoàn thành công. Lệnh đang chờ chưa giảm chỉ tiêu ấy nhưng đã chiếm hạn mức của nghĩa vụ hoàn; tạo lệnh mới có thể trả hai lần. Cần tra kết quả lần cũ và chỉ thay thế khi đã giải quyết trạng thái, hạn mức theo bằng chứng.
6. Không. Đây là ngoại lệ thiếu bảo đảm của một cam kết đã nhận, cần giữ lịch sử và xử lý theo thẩm quyền: tìm nguồn thay, xin đổi phương án hoặc hủy với quyền lợi tương ứng. Sửa lịch sử sẽ che lời hứa đã tạo và không giải quyết tiền, hàng hay quyền của các khách liên quan.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ mô hình nhận đơn, nguồn đồng hồ và kết quả tại điểm bằng hạn; không dùng đồng hồ khách làm trọng tài.
- [ ] Liên kết đúng lần xác nhận mua, phiên giỏ, phiên quyền và từng phần số lượng trước khi phân xử.
- [ ] Chứng minh nhận và dừng không cùng có hiệu lực cho một phạm vi, kể cả khi hai công việc đọc cùng bản cũ.
- [ ] Chuyển sang quyền theo đơn không tăng khả dụng hoặc tạo lượt trừ tồn thứ hai; tác vụ hết hạn cũ không nhả quyền đã chuyển.
- [ ] Chỉ tăng khả dụng theo lượng giải phóng đã xác minh tại đúng nguồn; phản hồi mất không sinh lệnh cộng tồn mới.
- [ ] Tiền đến sau quyết định dừng không thu hồi quyền hợp lệ của khách mới hoặc tự phục hồi giỏ đã hết điều kiện.
- [ ] Phân biệt ủy quyền, thu thực tế, nghĩa vụ hoàn và kết quả hoàn trong dữ liệu, màn hình và tiêu chí kiểm thử.
- [ ] Nhận lại cùng giao dịch hoặc cùng tác động không tăng thu, lượng trả, lượt mã hoặc nghĩa vụ hoàn.
- [ ] Hai khoản thu thật được giữ đủ bằng chứng và xử lý khoản thừa; không gộp vì trùng tiền.
- [ ] Hoàn đang chờ hoặc chưa rõ giữ hạn mức; lần thử thay thế không làm tổng hoàn vượt khoản thu và quyền được duyệt.
- [ ] Nhánh A dùng phân bổ gốc để hoàn 270.000 cho một áo; nhánh B hoàn 750.000 độc lập, không cộng dồn hai ca.
- [ ] Hồ sơ chưa rõ có người xử lý, căn cứ tra và điều kiện đóng riêng cho hàng, ưu đãi, tiền; bản xuất không chứa bí mật thanh toán.

## Ghi nhớ khi bàn giao

Khi bàn giao một thiết kế, hãy yêu cầu người đọc giải thích được cả hai câu: “Vì sao khách này có hoặc không có quyền được giao?” và “Tiền của khách đang ở đâu, còn nghĩa vụ gì?”. Nếu một nhãn trạng thái trả lời được câu thứ nhất nhưng che câu thứ hai, thiết kế vẫn chưa đủ để vận hành an toàn.

## Tài liệu tham khảo

1. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra việc xác minh nguồn, thông báo lặp và thứ tự nhận sự kiện; dùng để xác định bằng chứng tiền, không thay chính sách phân xử quyền hàng của cửa hàng.
2. [Stripe — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method): Tra phân biệt ủy quyền với thu tiền và hạn hiệu lực ủy quyền. Hạn tiền không phải hạn giữ tồn; cần đối chiếu hai hợp đồng riêng.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn toàn phần, hoàn một phần, giới hạn theo khoản thu và trạng thái chờ hoặc thất bại; dùng để tách nghĩa vụ phải trả khỏi tiền đã hoàn thành công.
