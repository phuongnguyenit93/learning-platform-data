# Đối chiếu đơn đặt trước với hàng gửi trực tiếp tại quầy

> **Trọng tâm bài học:** Đối chiếu dự kiến gửi với từng kiện thực sự được xuất trình, rồi xác lập đúng phạm vi hàng, dịch vụ và tiền được chấp thuận tại quầy. **Nguyên tắc cốt lõi:** Tìm thấy mã đặt trước, in nhãn hoặc thu phí không thay thế bằng chứng nhận giữ và bàn giao; mọi chênh lệch phải có kết quả xử lý truy vết được.

## Mục tiêu học tập

- Phân biệt dữ liệu dự kiến, dữ liệu quan sát tại quầy và kết quả tiếp nhận có hiệu lực.
- Xác định phạm vi đối chiếu theo từng kiện, không chỉ theo tổng số kiện.
- Thiết kế quy tắc xử lý thiếu, thừa, sai nhãn, sai thông tin, đặt trước hết hiệu lực và khách đổi quyết định.
- Mô tả bằng chứng bàn giao, khoản tiền thu tại quầy và khoản COD phải thu ở người nhận.
- Viết tiêu chí nghiệm thu để quét trùng, mất kết nối và cập nhật sai thứ tự không tạo thêm hàng hoặc thêm nghĩa vụ tiền.

## 1. Bài toán tại điểm gửi không chỉ là tìm thấy một mã đặt trước

Một khách hàng tạo yêu cầu gửi bốn kiện trên ứng dụng nhưng chỉ mang ba kiện đến quầy. Một kiện khác đi cùng khách lại thuộc lần gửi khác. Nhân viên quét mã đặt trước, in nhãn rồi thu tiền. Nếu hệ thống coi thao tác tìm thấy đơn hoặc in nhãn là đã nhận đủ hàng, sai lệch sẽ đi từ điểm gửi sang kho chia chọn, giao nhận và đối soát tiền thu hộ.

Phân tích nghiệp vụ cần trả lời hai câu hỏi riêng:

1. **Luồng đặt trước và luồng khai báo trực tiếp tại quầy khác nhau ở đâu, rồi hội tụ ở đâu?**
2. **Thông tin khách dự kiến gửi có khớp với những kiện thực sự được điểm gửi tiếp nhận không?**

Đơn đặt trước giúp chuẩn bị thông tin và dự kiến dịch vụ. Nó không thay thế việc kiểm đếm, kiểm tra điều kiện phục vụ, xác nhận thay đổi và ghi nhận bàn giao thực tế. Ngược lại, khách đến quầy chưa có đơn không có nghĩa là được bỏ qua các bước kiểm soát. Nhân viên phải tạo hồ sơ trước khi hoàn tất tiếp nhận và bàn giao sang tuyến vận chuyển.

Trong bài này, hàng hóa là hàng thông thường. Các mã, ngưỡng, mức phí và chính sách trong ví dụ là **quy ước giả định phục vụ học tập**, không phải quy định mặc định của mọi đơn vị vận chuyển.

## 2. Tách các đối tượng trước khi đặt tên trạng thái

| Đối tượng | Ý nghĩa tại điểm gửi | Không được suy ra chỉ từ đối tượng đó |
|---|---|---|
| Đơn hàng thương mại | Cam kết mua bán giữa bên bán và bên mua; có thể là nguồn dữ liệu khai báo | Không chứng minh người bán đã giao hàng cho đơn vị vận chuyển |
| Yêu cầu đặt trước | Dự kiến gửi hàng, địa chỉ, dịch vụ, số kiện, COD và thông tin người gửi | Không chứng minh hàng đã đến quầy, đã cân hoặc đã được nhận giữ |
| Vận đơn | Hồ sơ quản lý một phạm vi vận chuyển đã được xác lập theo chính sách dịch vụ | Không mặc nhiên bằng một đơn hàng hoặc một kiện |
| Kiện hàng | Đơn vị vật lý được dán nhãn, kiểm đếm và chuyển giao trách nhiệm | Hai lần quét cùng mã không tạo ra hai kiện |
| Phiên tiếp nhận tại quầy | Một lần làm việc có người thực hiện, điểm phục vụ, thời gian và kết quả đối chiếu | Một khách đến quầy không nhất thiết chỉ tạo một vận đơn |
| Lần giao | Một lần thực hiện giao tới người nhận trong chặng cuối | Không đồng nghĩa với một lần khách gửi hàng tại quầy |
| Giao dịch tiền | Một lần thanh toán, hoàn tiền hoặc thu hộ có chứng từ và mục đích cụ thể | Không phải bằng chứng hàng đã chuyển quyền quản lý |

Quan hệ một-nhiều phải được chốt theo mô hình của dịch vụ. Một đơn hàng có thể được tách thành nhiều vận đơn; một vận đơn có thể quản lý nhiều kiện nếu dịch vụ hỗ trợ. Không nên áp một quan hệ duy nhất cho toàn bộ mạng lưới chỉ vì màn hình hiện tại có một ô “mã đơn”.

Đặc biệt, cần phân biệt ba mốc:

- **Đã xuất trình:** nhân viên nhìn thấy hoặc quét một kiện để kiểm tra. Kiện có thể vẫn do khách giữ.
- **Đã nhận giữ:** điểm gửi thực sự nhận trách nhiệm bảo quản, có bằng chứng bàn giao tương ứng.
- **Đã chấp nhận vận chuyển:** phạm vi hàng, dịch vụ và điều kiện gửi đã được xác nhận theo thẩm quyền.

Một số điểm cho phép nhận giữ tạm trong lúc chờ duyệt; một số điểm không cho phép. Nếu có nhận giữ tạm, phải ghi nhận người chịu trách nhiệm và vị trí lưu giữ. Không được gọi hàng là “chưa nhận” chỉ vì hồ sơ vận chuyển chưa được duyệt trong khi hàng đã nằm trong khu vực do điểm gửi quản lý.

## 3. Hai luồng đầu vào, một cửa kiểm soát tiếp nhận

### 3.1. So sánh luồng đặt trước và luồng khai báo tại quầy

| Nội dung | Khách đã đặt trước | Khách khai báo trực tiếp |
|---|---|---|
| Nguồn thông tin ban đầu | Phiên bản đặt trước đang có hiệu lực | Lời khai và chứng từ do khách cung cấp tại quầy |
| Công việc đầu tiên | Xác định đúng mã, đúng người gửi, đúng phiên bản và điểm phục vụ | Tạo hồ sơ gửi, xác định người gửi và phạm vi hàng |
| Trọng tâm đối chiếu | Chênh lệch giữa dự kiến với thực tế | Độ đầy đủ và tính nhất quán của khai báo với thực tế |
| Nguy cơ nổi bật | Tái sử dụng mã cũ, đặt trước bị hủy, thiếu kiện, thông tin sửa ở nơi khác | Tạo trùng hồ sơ, nhập nhầm địa chỉ, bỏ sót kiện, gộp nhầm khách |
| Báo giá | Kiểm tra lại báo giá theo dữ liệu được xác nhận | Tính báo giá từ dữ liệu được xác nhận |
| Kết thúc hợp lệ | Xác nhận tập kiện thực nhận và lưu liên hệ với đặt trước | Xác nhận tập kiện thực nhận và hồ sơ được tạo tại quầy |

Cả hai luồng đều phải hội tụ ở một cửa kiểm soát chung: **kiện nào được nhận, theo điều kiện nào, ai giao, ai nhận, thu khoản gì và bằng chứng ở đâu**.

Nếu khách khai báo trực tiếp nhưng sau đó tìm thấy mã đặt trước, hệ thống cần hỗ trợ liên kết hoặc loại bỏ hồ sơ nháp theo quy tắc rõ ràng. Không giữ cả hai hồ sơ như hai lần nhận hàng độc lập. Việc liên kết cũng không được làm mất dấu ai đã tạo hồ sơ và dữ liệu nào đã được khách xác nhận.

### 3.2. Luồng nghiệp vụ đề xuất

```mermaid
flowchart TD
    A[Khách xuất trình hàng tại quầy] --> B{Có đặt trước?}
    B -->|Có| C[Kiểm tra mã và phiên bản còn hiệu lực]
    B -->|Không| D[Tạo hồ sơ khai báo tại quầy]
    C --> E[Đối chiếu từng kiện với hàng thực tế]
    D --> E
    E --> F{Có sai lệch cần xử lý?}
    F -->|Có| G[Phân loại sai lệch và xin xác nhận phù hợp]
    G --> H{Đủ điều kiện tiếp nhận?}
    F -->|Không| H
    H -->|Chưa| I[Ghi kết quả không nhận hoặc nhận giữ tạm có bằng chứng]
    H -->|Đủ| J[Chốt tập kiện, dịch vụ, phí và COD]
    J --> K[Ghi nhận bàn giao và phát hành biên nhận]
    K --> L[Bàn giao đúng tập kiện sang khâu tiếp theo]
```

Sơ đồ thể hiện logic nghiệp vụ, không bắt buộc quầy nào cũng dùng đúng thứ tự màn hình này. Nếu nghiệp vụ cho phép thu phí trước khi hoàn tất bàn giao, phải có đường xử lý hủy hoặc hoàn tiền khi cuối cùng không nhận hàng.

## 4. Đối chiếu trên ba lớp dữ liệu

### 4.1. Lớp dự kiến

Lưu dữ liệu tại thời điểm đặt trước cùng mã phiên bản: người gửi, người nhận, địa chỉ, dịch vụ, điểm gửi dự kiến, danh sách kiện, trọng lượng khai báo, COD, bên trả phí và điều kiện áp dụng báo giá.

Dữ liệu này là căn cứ giải thích chênh lệch. Không xóa lịch sử khai báo chỉ để các con số trên màn hình nhìn giống nhau.

### 4.2. Lớp quan sát tại quầy

Ghi những gì thực sự được quan sát: mã kiện đọc được, số kiện xuất trình, kết quả cân đo, tình trạng bao bì, thời điểm quan sát, thiết bị hoặc nhân viên ghi nhận. Nếu thiết bị cân lỗi hoặc mã không đọc được, ghi rõ chưa xác định; không tự điền giá trị khai báo vào ô “thực đo”.

Một lần quét có thể phục vụ tra cứu hoặc kiểm tra nhãn, chưa chắc là sự kiện bàn giao. Mục đích sự kiện cần rõ để không biến hoạt động kiểm tra thành bằng chứng tiếp nhận.

### 4.3. Lớp đã xác nhận

Đây là phạm vi được phép dùng để tổ chức vận chuyển và đối soát: tập kiện được nhận, dịch vụ áp dụng, trọng lượng tính phí theo chính sách, COD có hiệu lực, khoản thanh toán tại quầy và bằng chứng các bên chấp thuận thay đổi.

Ví dụ, khai báo 2,0 kg nhưng cân thực tế 2,2 kg không có nghĩa cước luôn tính theo 2,2 kg. Quy tắc tính phí có thể dùng trọng lượng quy đổi hoặc bậc cước của dịch vụ. Bài toán BA là chỉ rõ đầu vào và quy tắc đã được đơn vị kinh doanh phê duyệt, không tự đặt một công thức chung cho mọi dịch vụ.

### 4.4. Đối chiếu theo tập hợp định danh

Ký hiệu trong một phiên tiếp nhận:

- `E`: tập mã kiện dự kiến theo phiên bản đặt trước được dùng làm căn cứ.
- `P`: tập mã kiện thực sự được xuất trình.
- `A`: tập mã kiện được tiếp nhận vận chuyển sau khi xử lý sai lệch.

Từ đó:

- `E ∩ P`: kiện có trong dự kiến và đã xuất trình.
- `E − P`: kiện dự kiến nhưng chưa xuất trình.
- `P − E`: kiện xuất trình nhưng không thuộc dự kiến.
- `P − A`: kiện đã xuất trình nhưng chưa được nhận vận chuyển, phải có kết quả xử lý riêng.

Các tập này không thay thế kiểm tra chất lượng từng kiện. Một kiện nằm trong `E ∩ P` vẫn có thể sai người nhận, nhãn hỏng hoặc chưa đủ điều kiện phục vụ.

Nếu mã chưa đủ tin cậy để xác định một kiện, không được gán tùy tiện vào `P` như thể đã biết chắc danh tính. Tạo bản ghi quan sát chưa định danh hoặc quy trình xác minh riêng. Khi cấp mã thay thế, lưu quan hệ mã cũ, mã mới và căn cứ thay nhãn để tránh đếm hai lần.

## 5. Ma trận kiểm tra và quyền giải quyết sai lệch

| Hạng mục | Điều cần đối chiếu | Khi không khớp | Bằng chứng cần giữ |
|---|---|---|---|
| Đặt trước | Mã, trạng thái, phiên bản, hiệu lực, điểm phục vụ | Tra cứu nguồn có thẩm quyền; không dùng ảnh chụp cũ làm xác nhận cuối | Phiên bản được kiểm tra, kết quả và thời điểm kiểm tra |
| Người gửi | Người có quyền giao hàng hoặc sửa thông tin | Xác minh theo chính sách; không để người không có quyền đổi COD | Căn cứ ủy quyền hoặc kết quả xác minh cần thiết |
| Tập kiện | Đúng mã, đúng số lượng, không trùng định danh | Tách thiếu, thừa, trùng nhãn; không bù trừ bằng tổng số | Danh sách mã và kết quả từng kiện |
| Nhãn | Nhãn gắn đúng kiện, đọc được, không chồng nhãn gây nhầm | Xử lý nhãn theo thẩm quyền và lưu liên kết thay thế | Lý do, người thực hiện, mã trước và sau |
| Khối lượng và kích thước | Khai báo so với kết quả đo hợp lệ | Tính lại báo giá nếu cần; xin xác nhận trước khi chốt | Giá trị khai báo, giá trị đo, quy tắc tính phí |
| Tình trạng bao bì | Dấu hiệu rách, móp hoặc không phù hợp dịch vụ | Yêu cầu đóng gói lại, từ chối hoặc xử lý ngoại lệ được duyệt | Mô tả tình trạng, bằng chứng và kết quả bàn giao |
| Địa chỉ và dịch vụ | Khả năng phục vụ, thời hạn, điều kiện nhận tại điểm | Chuyển dịch vụ hoặc điểm gửi khi được chấp thuận | Dữ liệu trước/sau và xác nhận của người có quyền |
| Tiền | Cước tại quầy, bên trả phí, COD, phương thức thanh toán | Không gộp các nghĩa vụ; xác minh khoản chênh trước khi kết sổ | Biên nhận, mã giao dịch và mục đích từng khoản |

### Các nguyên tắc xử lý quan trọng

**Không khớp tổng số chưa chắc đã thiếu hàng; khớp tổng số chưa chắc đã đúng hàng.** Đặt trước có `A, B, C`, quầy thấy `A, B, X` thì đồng thời thiếu `C` và thừa `X`. Không được xác nhận “3/3 kiện hợp lệ”.

**Một thay đổi có thể cần nhiều điều kiện đồng thời.** Khách đồng ý đổi COD chưa có nghĩa điểm gửi được phép đổi dịch vụ. Nhân viên được cân lại hàng chưa có nghĩa được bỏ qua chênh lệch phí. Phải xác định quyền sửa, điều kiện hiệu lực và người chấp thuận theo từng trường dữ liệu.

**Không nhận và nhận giữ tạm là hai kết quả khác nhau.** Nếu khách mang kiện bị từ chối về, ghi rõ kiện đã được trả lại. Nếu khách để kiện lại chờ xử lý, phải có chứng từ nhận giữ và vị trí kiểm soát. Một nhãn trạng thái “chờ” chung chung không trả lời được ai đang chịu trách nhiệm.

**Báo giá không phải biên nhận hàng.** Tương tự, biên nhận tiền không thay thế biên nhận bàn giao vật lý. Các chứng từ có thể liên kết nhưng không nên nhập nhằng ý nghĩa.

## 6. Tiếp nhận một phần và đóng phần còn lại

Trước hết phải xác nhận dịch vụ có cho nhận một phần đặt trước hay không. Nếu không cho phép, chưa đủ kiện thì chưa thể chốt nhận vận chuyển theo hồ sơ đó; cách xử lý nhận giữ hoặc trả lại hàng phải rõ. Nếu cho phép, cần chọn mô hình quản lý có thể kiểm soát được.

### Mô hình A: nhiều lần tiếp nhận cho một đặt trước

Mỗi lần có tập kiện và bằng chứng bàn giao riêng. Mã kiện đã được nhận không được tiếp nhận lần nữa ở phiên sau. Hồ sơ đặt trước thể hiện phần đã nhận, phần còn chờ và thời hạn xử lý phần chờ.

### Mô hình B: chốt phạm vi mới và đóng phần không gửi

Khách xác nhận giảm phạm vi; dữ liệu có hiệu lực chuyển sang phiên bản mới. Lịch sử phiên bản ban đầu và lý do không nhận các kiện còn lại vẫn được giữ. Nếu khách gửi tiếp phần đã đóng, tạo yêu cầu phù hợp theo quy tắc của dịch vụ thay vì âm thầm mở lại biên nhận cũ.

Không trộn hai mô hình trong cùng một tình huống. Một kiện không thể vừa là “còn chờ trong đặt trước đang mở” vừa là “đã hủy khỏi phạm vi gửi” tại cùng một phiên bản hiệu lực.

### COD khi nhận một phần

Nếu COD được khai báo cho cả lô, cần biết khoản tiền gắn với đơn hàng, vận đơn hay từng kiện. Không được tự chia đều theo số kiện hoặc phân bổ theo cân nặng. Chỉ chốt phạm vi gửi một phần khi đã có quy tắc phân bổ hoặc số COD mới được người có quyền xác nhận.

Ngay cả khi có phân bổ theo kiện, việc giao thành công một phần ở chặng cuối vẫn phải tuân theo chính sách thu tiền của đơn hàng. Có dịch vụ cho phép thu theo phần giao; có dịch vụ yêu cầu giao đủ mới thu hoặc không cho tách giao. Điểm gửi cần truyền đúng điều kiện đó, không chỉ truyền một con số COD tổng.

## 7. Sản phẩm mẫu: khách đặt bốn kiện nhưng quầy nhận hai kiện

### 7.1. Dữ kiện

Điểm gửi giả định cho phép chốt phạm vi mới trước khi tiếp nhận. Nhân viên chỉ được đổi COD sau khi người gửi có quyền xác nhận. Dịch vụ trong ví dụ cho phép quản lý nhiều kiện trên một vận đơn và cho phép thu COD theo phần giao nếu đã có phân bổ được xác nhận.

Đặt trước `BK-042`, phiên bản `v1`, có bốn kiện:

| Kiện | Khối lượng khai báo | COD phân bổ dự kiến |
|---|---:|---:|
| A | 2,0 kg | 200.000 đồng |
| B | 2,0 kg | 250.000 đồng |
| C | 3,0 kg | 150.000 đồng |
| D | 3,0 kg | 300.000 đồng |
| **Tổng** | **10,0 kg** | **900.000 đồng** |

Báo giá ban đầu là 80.000 đồng, chưa thanh toán. Tại quầy:

- A cân được 2,1 kg, B cân được 2,2 kg; cả hai đủ điều kiện tiếp nhận.
- C cân được 3,4 kg nhưng bao bì cần đóng lại; khách mang về, không để điểm gửi nhận giữ.
- D không được mang tới.
- X nặng 1,0 kg đi cùng khách nhưng là hàng gửi khác, không thuộc `BK-042`.

Như vậy `E = {A, B, C, D}`, `P = {A, B, C, X}`. Hai tập đều có bốn phần tử nhưng không khớp: thiếu D và thừa X; C có xuất trình nhưng chưa được nhận.

### 7.2. Quyết định được xác nhận

Người gửi chọn chốt chỉ A và B cho `BK-042`; đóng phần C và D khỏi lần gửi này. Hệ thống lưu phiên bản `v2`, lý do của từng kiện bị loại và xác nhận của người gửi. C, D không tiếp tục ở trạng thái chờ trong một đặt trước đang mở.

Phạm vi có hiệu lực:

| Hồ sơ | Kiện được nhận | Khối lượng thực đo | COD có hiệu lực | Phí thu tại quầy |
|---|---|---:|---:|---:|
| Vận đơn W-042, liên kết BK-042 v2 | A, B | 4,3 kg | 450.000 đồng | 55.000 đồng |
| Hồ sơ gửi trực tiếp W-043 | X | 1,0 kg | 0 đồng | 25.000 đồng |
| C | Không nhận; khách mang về | Không cộng vào hàng nhận | Không đưa vào W-042 | Không thu phí gửi |
| D | Chưa xuất trình; đóng khỏi phạm vi | Không có kết quả cân tại quầy | Không đưa vào W-042 | Không thu phí gửi |

Các mức phí mới là kết quả báo giá giả định đã được khách đồng ý, không phải công thức tính từ trọng lượng trong bảng. Với `BK-042`, tổng COD có hiệu lực là `200.000 + 250.000 = 450.000 đồng`, không phải 900.000 đồng và cũng không phải một nửa của 900.000 do chia đều máy móc. Hai số tình cờ bằng nhau trong ví dụ nhưng căn cứ đúng là phân bổ A, B đã được xác nhận.

Quầy thu `55.000 + 25.000 = 80.000 đồng` phí gửi. Đây không phải khoản COD thu từ người nhận. Báo giá cũ cũng là 80.000 đồng nhưng không vì vậy mà có thể giữ nguyên hồ sơ cũ: tập kiện, phạm vi COD và nguồn phát sinh phí đều đã khác.

### 7.3. Những gì phải kiểm tra sau khi chốt

- Biên nhận W-042 liệt kê đúng A, B; biên nhận W-043 liệt kê đúng X.
- Bảng kê xuất khỏi điểm gửi có đúng ba kiện A, B, X; không có C hoặc D.
- Truy vết BK-042 giải thích được C bị trả lại tại quầy, D chưa xuất trình và cả hai đã đóng khỏi phạm vi v2.
- Trọng lượng thực đo của W-042 là 4,3 kg. Trọng lượng tính phí, nếu khác, có trường và căn cứ riêng.
- Tổng phí thanh toán 80.000 đồng có phân bổ 55.000 và 25.000; không ghi tăng khoản COD phải thu lên 530.000 đồng.
- W-042 mang điều kiện COD đã được xác nhận cho A, B, không tiếp tục đòi thu tiền của C hoặc D.

Nếu sau này A được giao, B giao chưa thành công, bằng chứng giao hàng và nhật ký lần giao phải xác định được phần đã giao. Chỉ trong chính sách cho phép như tình huống này, số phải thu cho A là 200.000 đồng, phần còn phải thu của B là 250.000 đồng. Một lần quét “đã giao” ở cấp vận đơn không đủ chứng minh cả hai kiện đã giao và đã thu đủ 450.000 đồng.

### 7.4. Bộ quy tắc đầu ra và căn cứ thiết kế

BA có thể chuyển kết quả phân tích thành bảng quy tắc dùng chung cho quầy, kho nhận và bộ phận đối soát như sau. Các dòng chỉ có hiệu lực sau khi có đủ kiểm tra, thẩm quyền và bằng chứng đã nêu; đây không phải phép tự động chấp nhận mọi kiện cùng mã đặt trước.

| Mã quy tắc | Điều kiện và hành động | Đầu ra phải kiểm chứng được |
|---|---|---|
| QT-01 | Nhận diện BK-042 v1 và kiểm đếm A, B, C, X | Lưu `E`, `P`; báo riêng D chưa xuất trình, X ngoài dự kiến, C cần đóng lại bao bì |
| QT-02 | Người gửi có quyền xác nhận chỉ gửi A, B, COD theo phân bổ và báo giá mới | Tạo v2 cho A, B; C đóng vì khách mang về, D đóng vì không gửi; lưu liên hệ và xác nhận chuyển v1 sang v2 |
| QT-03 | Hoàn tất bàn giao A, B và thanh toán phí gửi 55.000 đồng | Biên nhận W-042 có A, B, 4,3 kg thực đo; giao dịch phí liên kết riêng; COD phải thu vẫn là 450.000 đồng, chưa coi đã thu |
| QT-04 | X được khai báo trực tiếp, đủ điều kiện và khách xác nhận phí 25.000 đồng | Hồ sơ W-043 chỉ có X, 1,0 kg, COD 0; không thêm X vào BK-042 để bù D |
| QT-05 | Nhân viên bàn giao hàng thực nhận cho tuyến | Bảng kê liệt kê A, B, X; bên giao nhận xác nhận đúng ba định danh, không chỉ xác nhận số lượng 3 |
| QT-06 | Chặng cuối giao A hợp lệ, B chưa giao; ghi nhận thu 180.000 đồng | Liên kết bằng chứng giao A, lần giao, bảng kê COD; ghi chênh thiếu 20.000 đồng của A, còn nghĩa vụ 250.000 đồng của B; không đóng W-042 đã thu đủ |

**Bốn quyết định thiết kế và lý do:**

1. Dùng phiên bản v2 và mô hình chốt phạm vi mới vì khách đã chọn đóng C, D. Giữ v1 để giải thích chênh lệch, nhưng không để C, D tiếp tục sinh việc chờ nhận.
2. Giữ kết quả từng kiện vì C đã xuất trình còn D chưa đến; cùng bị loại khỏi vận chuyển nhưng trách nhiệm vật lý và căn cứ xử lý khác nhau.
3. Tạo W-043 riêng cho X vì hàng ngoài dự kiến cần hồ sơ và chấp thuận riêng. Việc số tiền phí tổng vẫn bằng báo giá cũ không làm hai phạm vi gửi trở thành một.
4. Tách phí, COD phải thu và tiền COD thực thu để lỗi tiền không làm biến đổi sự thật hàng đã giao. Bằng chứng giao hàng và bảng kê COD phải cùng tham chiếu phạm vi A, B đã xác nhận.

**Nhánh ngoại lệ sau khi chốt:** Thiết bị không nhận được phản hồi và gửi lại thao tác xác nhận W-042. Với cùng mã thao tác, phiên tiếp nhận và tập A, B, hệ thống trả lại kết quả đã có, không tạo biên nhận hay thu phí lần hai. Nếu yêu cầu gửi lại mang v1 thay vì v2 hoặc có thêm C, đó là xung đột cần rà soát chứ không phải bản gửi lặp hợp lệ; hàng vẫn thuộc trách nhiệm đã được chứng minh bởi bàn giao trước đó.

Ba tiêu chí nghiệm thu đầu-cuối của sản phẩm mẫu:

- **Cho trước** v1 và các quan sát tại quầy; **khi** khách xác nhận v2 nhưng chưa bàn giao A, B; **thì** chưa ghi A, B đã được nhận giữ chỉ dựa vào việc in nhãn, và C, D không được đưa vào bảng kê hàng đã nhận.
- **Cho trước** W-042 đã được tiếp nhận, có biên nhận và phí 55.000 đồng đã thanh toán; **khi** cùng thao tác xác nhận được gửi lại; **thì** tập kiện, trách nhiệm và khoản thực thu không tăng, đồng thời truy được kết quả xử lý lần gửi lại.
- **Cho trước** bảng kê tuyến có A, B, X; **khi** đối chiếu với hai biên nhận; **thì** mỗi kiện khớp đúng một hồ sơ gửi có hiệu lực, còn bằng chứng thu 80.000 đồng phí không được dùng làm bằng chứng thu COD 450.000 đồng.

## 8. Nhật ký sự kiện, quét trùng và cập nhật sai thứ tự

### 8.1. Một bản ghi sự kiện cần trả lời điều gì?

Không cần bắt đầu bằng thiết kế cơ sở dữ liệu chi tiết, nhưng yêu cầu nghiệp vụ phải xác định được:

| Nhóm thông tin | Nội dung cần truy được |
|---|---|
| Danh tính | Mã sự kiện, mã phiên tiếp nhận, mã kiện, liên hệ đặt trước và vận đơn |
| Ngữ cảnh | Điểm gửi, người thực hiện, thiết bị hoặc kênh nhập, mục đích quét |
| Thời gian | Thời điểm hành động xảy ra và thời điểm hệ thống nhận được dữ liệu |
| Dữ liệu đối chiếu | Phiên bản đặt trước, kết quả quan sát, sai lệch và quyết định xử lý |
| Bàn giao | Bên giao, bên nhận, tập kiện và bằng chứng nhận giữ hoặc tiếp nhận |
| Điều chỉnh | Sự kiện được sửa, lý do, người duyệt và kết quả có hiệu lực |

Chỉ lưu trạng thái cuối cùng sẽ khó giải thích vì sao nhân viên nhận hai kiện trong khi đặt trước ban đầu có bốn kiện. Nhật ký cần giữ được chuỗi quyết định đủ cho vận hành và giải quyết tranh chấp, với quyền truy cập và thời hạn lưu theo chính sách áp dụng.

### 8.2. Quét trùng trong cùng phiên

Cùng kiện A được quét ba lần vì thiết bị phản hồi chậm. Hệ thống có thể lưu các lượt quan sát, nhưng kết quả tiếp nhận chỉ ghi nhận A một lần. Việc quét lại để kiểm tra không được tạo thêm kiện, thu thêm phí hoặc phát hành thêm một vận đơn có hiệu lực.

Không nên chặn cứng mọi sự kiện có cùng mã kiện suốt vòng đời: A còn cần được quét lúc nhập kho, xuất kho và giao. Quy tắc chống trùng phải xét đúng loại sự kiện, phiên công việc và định danh thao tác.

### 8.3. Quét tại hai quầy hoặc hai điểm

Nếu A đã có bằng chứng tiếp nhận đang có hiệu lực ở điểm thứ nhất, điểm thứ hai không được tạo thêm một lần tiếp nhận độc lập chỉ vì khách đưa lại cùng mã đặt trước. Cần xác minh đây là quét tra cứu, bàn giao nội bộ, trả lại hàng hay nhãn bị sử dụng sai.

Bàn giao từ điểm gửi sang tài xế là chuyển trách nhiệm tiếp theo, không phải lần khách gửi mới. Hai sự kiện có thể cùng mã kiện nhưng khác ý nghĩa và khác bên giao nhận.

### 8.4. Sự kiện đến sai thứ tự

Một bản ghi nhận hàng bị gửi chậm, trong khi hệ thống đã nhận bản ghi bàn giao cho tuyến. Không được lấy thứ tự dữ liệu đến máy chủ để xóa hoặc hạ trạng thái vật lý một cách máy móc. Cần kiểm tra thời gian xảy ra, quan hệ trước-sau và bằng chứng của cả hai sự kiện.

Tuy nhiên, cũng không được tự hợp thức hóa sự kiện mâu thuẫn. Nếu không có bằng chứng nhận tại điểm gửi, bản ghi xuất tuyến phải được gắn ngoại lệ để điều tra. Mục tiêu là phản ánh đúng trách nhiệm, không phải ép chuỗi dữ liệu thành một đường đẹp.

### 8.5. Khách hủy hoặc sửa đặt trước trong lúc quầy đang làm

Trước khi chốt tiếp nhận, quầy cần xác nhận phiên bản vẫn hợp lệ. Nếu có thay đổi cạnh tranh, không âm thầm chọn dữ liệu mới nhất để ghi đè kết quả cân và quyết định tại quầy. Đưa ra sai lệch cụ thể: trường nào đổi, ai có quyền xác nhận, phần nào phải tính lại.

Sau khi đã nhận giữ, một lệnh hủy đặt trước không đồng nghĩa với việc hàng đã trở lại tay khách. Cần quy trình dừng xử lý hoặc trả hàng có bằng chứng bàn giao ngược. Trạng thái dữ liệu và trách nhiệm vật lý phải được giải quyết cùng nhau.

## 9. Mất kết nối: xác định giới hạn vận hành trước khi thiết kế nút bấm

Có hai phương án nghiệp vụ khác nhau, không thể dùng chung một nhãn “offline” rồi để nhân viên tự quyết.

### Phương án không nhận hàng khi không xác minh được

Quầy có thể ghi nháp dữ liệu quan sát nhưng chưa nhận giữ, chưa phát hành xác nhận tiếp nhận chính thức. Khách được thông báo rõ và vẫn giữ hàng. Khi mạng trở lại, nhân viên xác minh lại đặt trước trước khi chốt.

### Phương án cho phép nhận giữ tạm

Quầy phát hành biên nhận tạm có mã duy nhất, ghi tập kiện, người giao nhận, thời điểm, vị trí lưu giữ và hạn xử lý. Hồ sơ thể hiện rõ chưa hoàn tất xác nhận điều kiện vận chuyển. Không đưa hàng sang tuyến nếu chính sách chưa cho phép.

Khi kết nối phục hồi:

1. Đối chiếu bản ghi tạm với đặt trước có thẩm quyền và mọi phiên nhận có liên quan.
2. Phát hiện trùng hoặc xung đột trước khi chuyển thành tiếp nhận chính thức.
3. Giữ liên hệ giữa biên nhận tạm và kết quả cuối; không tạo thêm một lần nhận vật lý mới.
4. Nếu không đủ điều kiện, xử lý theo thỏa thuận nhận giữ, liên hệ khách qua quy trình được phép và ghi nhận việc trả lại thực tế.
5. Chỉ kết thúc ngoại lệ khi hàng, dữ liệu và tiền liên quan đều có kết quả rõ ràng.

Không được đổi thời gian thực tế nhận giữ thành thời gian đồng bộ để che việc chậm xử lý. Hai mốc thời gian phục vụ hai câu hỏi khác nhau.

## 10. Kiểm soát tiền và trách nhiệm bàn giao

### 10.1. Tách ba con số

- **Cước dự kiến:** số tiền ước tính từ khai báo, có điều kiện áp dụng.
- **Phí thực thu tại quầy:** khoản khách thực sự thanh toán cho mục đích xác định, có chứng từ.
- **COD phải thu tại nơi nhận:** nghĩa vụ thu hộ gắn với phạm vi hàng và chính sách giao đã được xác nhận.

Trong ví dụ W-042, phí tại quầy là 55.000 đồng; COD là 450.000 đồng. Hai khoản có thể xuất hiện trên cùng màn hình nhưng không được cộng thành một khoản “đã thu”.

Nếu phí đã thanh toán trước rồi phạm vi hàng thay đổi, cần quy tắc xác định khoản phải trả thêm hoặc hoàn lại. Không ghi giao dịch hoàn chỉ vì báo giá giảm khi chưa xác định giao dịch gốc đã thực sự thành công.

### 10.2. Từ tiếp nhận đến đối soát COD

Bảng kê rời điểm gửi xác nhận tập kiện bàn giao, không chứng minh tiền đã được thu tại người nhận. Bằng chứng giao hàng xác nhận kết quả giao theo phạm vi cụ thể; bảng kê COD và chứng từ nộp tiền xác nhận các bước tiền tiếp theo. Phải nối được các căn cứ này nhưng không dùng một căn cứ thay cho tất cả.

Giả sử A được giao hợp lệ và phải thu 200.000 đồng theo điều kiện đã nêu, nhưng bản ghi thu tiền chỉ có 180.000 đồng. Hệ thống cần ghi chênh lệch 20.000 đồng để xử lý, không sửa ngược COD khai báo tại quầy xuống 180.000 đồng cho khớp. Nếu có điều chỉnh thương mại hợp lệ, nó phải là một quyết định được phê duyệt và truy vết riêng.

### 10.3. Bất biến để kiểm soát phiên tiếp nhận

- Mỗi kiện được tiếp nhận có đúng phạm vi hồ sơ hiệu lực, không đồng thời thuộc hai lần nhận hàng độc lập chưa được giải quyết.
- Tập kiện trên biên nhận khớp tập kiện đã bàn giao, không chỉ khớp tổng số.
- Mọi kiện đã xuất trình nhưng không được nhận đều có kết quả rõ: khách giữ, đã trả lại hoặc được nhận giữ tạm.
- Mọi sửa đổi phạm vi, COD và nghĩa vụ phí đều có thẩm quyền và căn cứ.
- Tiền mặt, chuyển khoản, hoàn phí và COD được đối soát theo mục đích; không bù trừ tùy tiện để hết chênh.
- Việc sửa dữ liệu không xóa bằng chứng về trách nhiệm đã phát sinh trước đó.

## 11. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí dưới đây là mẫu để BA thảo luận với vận hành, tài chính và bộ phận quản lý dịch vụ. Các trường hợp chưa có chính sách phải được chốt trước khi phát triển.

| Tình huống | Kết quả phải quan sát được |
|---|---|
| Đặt trước A, B, C; xuất trình A, B, X | Báo riêng thiếu C và thừa X; không xác nhận đủ chỉ vì cùng ba kiện |
| A được quét nhiều lần trong một phiên | Số kiện nhận và phí không tăng; các lượt kiểm tra không biến thành nhận mới |
| Một kiện có hai nhãn nhưng chưa xác minh | Không tự coi là hai kiện; chờ xử lý định danh theo quy tắc |
| Chỉ nhận A, B từ đặt trước bốn kiện | Có xác nhận phạm vi và COD mới; phần còn lại có trạng thái, lý do và trách nhiệm rõ |
| Không có quy tắc COD cho nhận một phần | Chưa chốt COD bằng phép chia tự động; yêu cầu quyết định có thẩm quyền |
| Khách từ chối mức phí tính lại | Không tự chốt như khách đã đồng ý; xử lý hàng và tiền đã thu nếu có |
| Nhận giữ tạm khi mất mạng | Có biên nhận tạm và danh sách kiện; đồng bộ không tạo lần nhận vật lý thứ hai |
| Dữ liệu nhận hàng đến sau dữ liệu xuất tuyến | Không lùi trạng thái tùy tiện; kiểm tra chuỗi bằng chứng và đánh dấu ngoại lệ khi thiếu căn cứ |
| Hủy đặt trước sau khi điểm gửi đã giữ hàng | Không tự coi hàng đã trả khách; có quy trình dừng hoặc bàn giao trả lại |
| Phí tại quầy đã thu, giao dịch phản hồi chậm | Kiểm tra kết quả giao dịch gốc trước khi thu lại, không ghi nhận hai lần tiền |

### Ba tiêu chí diễn đạt theo điều kiện, hành động, kết quả

**Nhận một phần có xác nhận:** Với BK-042 v1 có A, B, C, D, khi người gửi xác nhận chỉ gửi A, B và COD 450.000 đồng, hệ thống chốt W-042 theo v2, giữ lịch sử v1, ghi rõ C mang về và D chưa xuất trình; biên nhận không liệt kê C, D là hàng đã nhận.

**Đồng bộ lại cùng bản ghi tạm:** Với biên nhận tạm T-17 đã ghi nhận A, B tại điểm gửi, khi thiết bị gửi lại cùng thao tác do chưa nhận phản hồi, hệ thống chỉ có một nghĩa vụ nhận giữ cho A, B theo T-17; người vận hành tra được kết quả đồng bộ và hồ sơ chính thức nếu đã được xác nhận.

**Giao một phần và lệch COD:** Với W-042 cho phép giao và thu theo phân bổ A 200.000 đồng, B 250.000 đồng, khi chỉ A có bằng chứng giao hợp lệ nhưng ghi nhận thu 180.000 đồng, hệ thống không đóng cả vận đơn là đã giao và thu đủ; thể hiện A đã giao, B chưa giao, chênh tiền 20.000 đồng ở phần A và nghĩa vụ còn lại của B tách biệt.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Đặt trước ba kiện, quầy thấy ba kiện nên chốt đủ dù một mã khác | Chỉ so tổng lượng; kiện thiếu bị che bởi hàng ngoài dự kiến, kho nhận sai phạm vi | So tập mã: `{A,B,C}` với `{A,B,X}` phải báo thiếu C và thừa X; xác minh riêng từng mã trước khi chốt |
| In nhãn là chuyển ngay sang “đã tiếp nhận” | Nhầm thao tác chuẩn bị với chuyển trách nhiệm; hàng còn do khách giữ nhưng điểm gửi đã bị ghi nhận chịu trách nhiệm | Tách sự kiện in nhãn khỏi nhận giữ; chỉ ghi nhận giữ sau bàn giao có người giao, người nhận và tập kiện rõ |
| Nhận hai trong bốn kiện rồi chia đôi COD của cả lô | Chưa xác định đối tượng mang nghĩa vụ tiền; thu sai dù số tiền có thể tình cờ đúng | Tra phân bổ được phê duyệt hoặc xin xác nhận COD mới; không có căn cứ thì chưa chốt phạm vi nhận một phần |
| Quét lại vì phản hồi chậm làm tăng số kiện hoặc phát sinh phí mới | Không phân biệt gửi lại thao tác với một sự kiện nghiệp vụ mới; có thể nhận trùng hoặc thu trùng | Nhận diện mã thao tác trong đúng phiên, loại sự kiện và kiện; gửi lại hợp lệ phải trả kết quả cũ, dữ liệu khác phải báo xung đột |
| Đồng bộ muộn làm trạng thái từ “đã bàn giao tuyến” lùi về “đã nhận tại quầy” | Dùng thời gian máy chủ nhận dữ liệu thay cho quan hệ nghiệp vụ; không còn thấy đúng bên đang giữ hàng | Lưu cả hai mốc thời gian, đối chiếu bằng chứng và quan hệ bàn giao; sự kiện nhận muộn bổ sung lịch sử, thiếu căn cứ thì mở ngoại lệ |
| Xóa biên nhận tạm khi phát hiện đặt trước đã hủy | Muốn làm sạch hồ sơ nhưng làm mất dấu hàng thực tế đang được điểm gửi giữ | Giữ biên nhận tạm, vị trí hàng và trách nhiệm; liên kết quyết định từ chối, hồ sơ mới hoặc bàn giao trả lại theo thẩm quyền |
| Cộng phí tại quầy vào COD hoặc giảm COD xuống bằng số thực thu | Trộn nghĩa vụ dịch vụ với thu hộ, che chênh lệch và gây quyết toán sai | Tách mục đích từng giao dịch; COD phải thu 200.000 đồng, thực thu 180.000 đồng phải hiện chênh 20.000 đồng, không tự sửa căn cứ phải thu |

## Bài thực hành

### Bài tập 1: tổng số kiện bằng nhau

Đặt trước Q gồm K1, K2, K3, COD lần lượt là 100.000, 180.000 và 220.000 đồng. Khách mang K1, K3, K9. K9 thuộc một lần gửi khác. Dịch vụ cho phép chốt phạm vi mới nếu người gửi xác nhận; chưa có xác nhận nào tại thời điểm kiểm tra.

Hãy lập bảng tập dự kiến, tập xuất trình, thiếu/thừa; liệt kê những việc chưa được phép chốt và tính khoản COD có thể đề nghị khách xác nhận cho K1, K3. Nêu kết quả cần ghi cho K2 và K9 trước khi kết thúc phiên.

### Bài tập 2: khách rời quầy trong lúc mất mạng

Nhân viên nhận giữ hai kiện, cấp biên nhận tạm T-22 theo chính sách cho phép và đặt hàng trong khu chờ. Sau khi mạng trở lại, đặt trước được phát hiện đã bị hủy trước thời điểm nhận giữ. Một thiết bị khác cũng có lượt tra cứu cùng mã nhưng không có bằng chứng nhận hàng.

Hãy lập hai danh sách “đã chắc chắn” và “cần xác minh”, sau đó mô tả hai hướng kết thúc hồ sơ theo kết quả xác minh. Giải thích vì sao không được xóa T-22 hoặc tự động biến lượt tra cứu thành lần nhận thứ hai.

### Bài tập 3: tiền tại quầy và tiền ở người nhận

Một khách gửi trực tiếp hai kiện trên vận đơn R. Khách thanh toán 60.000 đồng phí gửi. COD có hiệu lực là 700.000 đồng và dịch vụ không cho giao một phần. Khi giao, một kiện không đủ điều kiện bàn giao nên lần giao chưa hoàn tất. Nhân viên giao nhận nhập nhầm “đã thu đủ COD”; chưa có chứng từ thu tiền hoặc nộp tiền tương ứng.

Hãy nêu các dữ liệu cần đối chiếu, các trạng thái không được tự suy diễn và cách giữ dấu vết điều chỉnh. Viết một tiêu chí nghiệm thu cho trường hợp đã xác minh bản ghi “đã thu đủ COD” là nhập sai.

### Bài tập 4: thiết kế kiểm soát phiên chốt có thay đổi cạnh tranh

Đặt trước Z v3 có M1, M2, COD phân bổ 150.000 và 350.000 đồng, phí dự kiến chưa thanh toán là 40.000 đồng. Tại quầy, hai kiện đủ điều kiện và khách đồng ý báo giá này, nhưng chưa bàn giao vật lý. Trước lúc chốt, nguồn có thẩm quyền đã lưu v4 đổi người nhận và nâng COD M2 lên 400.000 đồng theo yêu cầu của chủ hàng có quyền; chính sách yêu cầu người gửi tại quầy xác nhận lại mọi thay đổi người nhận, COD và báo giá liên quan. Nhân viên quầy không được tự chọn bỏ qua v4. Khi phát hiện xung đột, khách vẫn giữ hàng. Sau khi được giải thích, khách xác nhận v4 và phí 40.000 đồng không đổi; hàng được bàn giao, giao dịch thanh toán duy nhất P-08 thành công. Thiết bị gửi lặp cùng thao tác chốt C-08 một lần nữa vì thiếu phản hồi.

Hãy tạo bảng quyết định ba thời điểm: phát hiện v4, hoàn tất xác nhận và bàn giao theo v4, nhận lại C-08. Với mỗi thời điểm, ghi phiên bản hiệu lực, bên giữ hàng, tập kiện nhận, phí đã thu và COD phải thu. Viết ba tiêu chí nghiệm thu kiểm soát xung đột, chống nhận trùng và chống ghi thu phí trùng. Giả định không phát sinh lần sửa phiên bản mới sau khi khách xác nhận v4.

<details>
<summary>Đáp án gợi ý cho Bài tập 1–4</summary>

**Bài tập 1:** Bảng đối chiếu:

| Nội dung | Kết quả |
|---|---|
| Dự kiến `E` | `{K1,K2,K3}` |
| Xuất trình `P` | `{K1,K3,K9}` |
| Thiếu `E − P` | `{K2}` |
| Thừa `P − E` | `{K9}` |

Chưa được khẳng định đã nhận đủ ba kiện. COD đề nghị cho K1, K3 là `100.000 + 220.000 = 320.000 đồng`, nhưng chỉ có hiệu lực sau xác nhận theo chính sách. Không được chốt nhận, phí hay COD mới chỉ dựa trên đề nghị; còn phải kiểm tra hàng và hoàn tất bàn giao. K9 phải được xác định hồ sơ riêng, không dùng để thay K2. Nếu khách chọn chốt phạm vi mới, phải xin xác nhận đóng K2 khỏi phạm vi đó và ghi lý do chưa xuất trình. Chỉ để K2 tiếp tục chờ khi dịch vụ có mô hình nhiều lần tiếp nhận được phê duyệt riêng; không tự suy ra khả năng này từ việc cho phép chốt phạm vi mới. Không để K2 vừa đóng vừa chờ trong cùng phiên bản, vì như vậy không xác định được phần nghĩa vụ gửi còn mở.

**Bài tập 2:** Chắc chắn điểm gửi đã thực sự nhận giữ hai kiện và đã cấp T-22; trách nhiệm bảo quản không biến mất khi phát hiện đặt trước bị hủy. Lượt tra cứu ở thiết bị khác không chứng minh nhận hàng. Cần xác minh mốc thời gian, căn cứ nhận giữ, thẩm quyền xử lý hồ sơ thay thế và khả năng vận chuyển theo chính sách. Nếu đủ điều kiện và có chấp thuận cần thiết, liên kết T-22 với hồ sơ nhận chính thức, không ghi một lần nhận vật lý mới. Nếu không đủ điều kiện, tiếp tục kiểm soát khu chờ cho đến khi bàn giao trả lại có bằng chứng theo thỏa thuận nhận giữ. Không xóa T-22 vì phải truy được bên chịu trách nhiệm trong toàn bộ khoảng thời gian hàng ở điểm gửi.

**Bài tập 3:** 60.000 đồng là phí gửi đã thanh toán, không phải bằng chứng đã thu 700.000 đồng COD. Cần đối chiếu tập kiện giao thực tế, nhật ký lần giao, bằng chứng giao hàng, bản ghi thu tiền và bảng kê COD, chứng từ nộp tiền liên quan. Không tự xác nhận giao đủ khi một kiện chưa được bàn giao và chính sách không cho giao một phần; chưa có chứng từ cũng không đủ để tự kết luận chắc chắn không có tiền thực thu. Phải xác minh riêng trạng thái hàng và tiền. Khi xác minh nhập sai, điều chỉnh liên kết bản ghi gốc, lý do, người có quyền xử lý và kết quả xác minh; không sửa ngược COD hoặc xóa lần giao. Tiêu chí: **Cho trước** kết quả xác minh bản ghi thu đủ là sai và lần giao chưa hoàn tất; **khi** người có quyền duyệt điều chỉnh; **thì** hệ thống không còn thể hiện đã thu đủ, giữ COD phải thu 700.000 đồng, phản ánh kết quả tiền đã xác minh và truy được cả bản ghi gốc lẫn điều chỉnh, không tác động phí 60.000 đồng.

**Bài tập 4:** Bảng kết quả mong đợi:

| Thời điểm | Phiên bản và điều kiện | Bên giữ hàng / tập kiện đã nhận | Phí thực thu | COD phải thu cho vận chuyển đã chốt |
|---|---|---|---:|---|
| Phát hiện v4 | Nguồn có thẩm quyền là v4; quầy đang dựa v3 nên phải xác nhận lại, chưa chốt | Khách giữ M1, M2; tập nhận rỗng | 0 đồng | Chưa phát sinh hồ sơ vận chuyển được chốt; v4 đề xuất tổng 550.000 đồng |
| Đã xác nhận, bàn giao và thanh toán | Chốt theo v4, lưu xác nhận và liên hệ v3 | Điểm gửi giữ M1, M2; tập nhận `{M1,M2}` | 40.000 đồng theo P-08 | 550.000 đồng, gồm 150.000 và 400.000 đồng; chưa phải COD đã thu |
| Nhận lại C-08 cùng nội dung | Giữ nguyên kết quả chốt v4 | Vẫn một lần nhận M1, M2 tại điểm gửi | Vẫn 40.000 đồng | Vẫn 550.000 đồng |

Ba tiêu chí: (1) **Cho trước** quầy dựa v3 nhưng nguồn đã có v4; **khi** yêu cầu chốt; **thì** phải chỉ rõ trường thay đổi và chưa xác nhận tiếp nhận trước khi đủ chấp thuận theo v4. (2) **Cho trước** C-08 đã thành công; **khi** nhận lại cùng thao tác và nội dung; **thì** trả kết quả cũ, vẫn chỉ có hai kiện và một bằng chứng nhận hiệu lực. (3) **Cho trước** P-08 đã thành công; **khi** C-08 gửi lại; **thì** vẫn chỉ ghi 40.000 đồng phí đã thu, không tạo khoản thu mới. Lý do là v4 thay đổi điều kiện gửi cần chấp thuận mới, còn bản gửi lặp sau đó không phải giao dịch hàng hay tiền mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đơn hàng thương mại có hai kiện chưa đủ để kết luận phải có hai vận đơn và hai lần giao?
2. Một kiện đã xuất trình nhưng không được chấp nhận vận chuyển có nhất thiết vẫn do khách giữ không? Cần kiểm tra bằng chứng gì?
3. Khi khách khai báo trực tiếp rồi mới tìm thấy đặt trước, vì sao không nên giữ hai hồ sơ như hai lần nhận độc lập?
4. Cần lưu cả thời điểm sự kiện xảy ra và thời điểm hệ thống nhận dữ liệu để giải quyết câu hỏi vận hành nào?
5. Bảng kê xuất khỏi điểm gửi, bằng chứng giao hàng và bảng kê COD chứng minh ba việc khác nhau như thế nào?
6. Vì sao chỉ xác nhận của khách chưa luôn đủ để nhân viên quầy thay đổi mọi trường dịch vụ hoặc COD?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Đơn hàng thể hiện quan hệ mua bán, kiện là đơn vị vật lý, vận đơn là phạm vi quản lý vận chuyển, còn lần giao là một lần thực hiện giao. Quan hệ giữa chúng tùy dịch vụ; hai kiện có thể thuộc một vận đơn và được giao cùng một lần hoặc qua nhiều lần, nên phải xác lập quan hệ chứ không suy từ số lượng kiện.
2. Không nhất thiết. Kiện có thể được khách mang về hoặc điểm gửi nhận giữ tạm; cần đối chiếu biên nhận tạm, bằng chứng trả lại, người giao nhận và vị trí hàng. Trách nhiệm theo bàn giao thực tế, không theo nhãn “chưa chấp nhận vận chuyển”.
3. Hai hồ sơ có thể cùng mô tả một lô hàng và một lần bàn giao, dẫn tới đếm trùng kiện hoặc thu trùng. Cần liên kết đúng nguồn đặt trước và hồ sơ nháp, đóng hoặc loại bỏ nháp theo quy tắc nhưng giữ lịch sử tạo và xác nhận, không phát sinh lần nhận vật lý mới.
4. Hai mốc giúp phân biệt hàng được nhận trước khi bàn giao tuyến nhưng dữ liệu gửi muộn, với một chuỗi nghiệp vụ thực sự mâu thuẫn. Chúng hỗ trợ đối chiếu bằng chứng và xác định trách nhiệm; không tự động chứng minh sự kiện hợp lệ nếu thiếu bằng chứng bàn giao.
5. Bảng kê xuất xác nhận tập kiện chuyển trách nhiệm sang khâu tiếp theo. Bằng chứng giao hàng xác nhận phạm vi và kết quả giao cho người nhận. Bảng kê COD ghi nhận phần tiền thu hộ để đối soát, cần liên kết chứng từ liên quan; không nguồn nào một mình chứng minh đồng thời cả hàng và toàn bộ tiền đã hoàn tất.
6. Khách xác nhận ý chí gửi nhưng nhân viên vẫn bị giới hạn quyền sửa và điều kiện dịch vụ. Ví dụ đổi COD cần người gửi có quyền xác nhận và nhân viên có thẩm quyền ghi nhận; đổi dịch vụ còn phải kiểm tra khả năng phục vụ, báo giá và phê duyệt cần thiết để không hứa vượt khả năng vận hành.

</details>

## Checklist nghiệm thu

- [ ] Xác định được nguồn đặt trước hoặc khai báo tại quầy, phiên bản dùng để chốt và người có quyền xác nhận.
- [ ] Tách tập dự kiến, tập xuất trình và tập được nhận theo mã kiện; ca cùng số lượng nhưng khác một mã vẫn báo thiếu và thừa riêng.
- [ ] Mỗi kiện chưa được nhận có kết quả rõ: khách giữ, đã trả lại có bằng chứng hoặc được nhận giữ tạm tại vị trí xác định.
- [ ] In nhãn, cân đo hoặc quét tra cứu không tự tạo sự kiện bàn giao; biên nhận tiếp nhận chỉ chứa tập kiện thực nhận.
- [ ] Nhận một phần tuân theo đúng một mô hình đã chọn; phần còn lại không đồng thời bị đóng và còn chờ tại cùng phiên bản.
- [ ] COD nhận một phần có phân bổ hoặc xác nhận hợp lệ; thiếu căn cứ thì chưa chốt bằng phép chia tự động.
- [ ] Phí dự kiến, phí thực thu và COD phải thu được tách biệt; khoản hoàn hoặc thu bổ sung liên kết giao dịch gốc và căn cứ điều chỉnh.
- [ ] Gửi lại cùng thao tác nhận hoặc thanh toán không tăng số kiện, số biên nhận có hiệu lực hay số tiền đã thu; nội dung khác được báo xung đột.
- [ ] Sự kiện nhận đến sau sự kiện xuất tuyến không làm lùi trách nhiệm máy móc; kiểm tra được hai mốc thời gian và chuỗi bằng chứng.
- [ ] Mất kết nối tuân thủ phương án được duyệt; nếu nhận giữ tạm thì có mã biên nhận duy nhất và đồng bộ không tạo nhận vật lý lần hai.
- [ ] Thay đổi phiên bản trước chốt được kiểm tra lại; hủy sau nhận giữ không tự chứng minh đã trả hàng cho khách.
- [ ] Bảng kê tuyến khớp định danh trên biên nhận; khi giao một phần, bằng chứng giao, lần giao, bảng kê COD và chênh tiền truy được về đúng phần hàng.

## Kết luận

Đặt trước cung cấp ý định gửi; quầy xác lập những gì thực sự được xuất trình, nhận giữ và chấp nhận vận chuyển. Luồng gửi trực tiếp khác ở cách hình thành hồ sơ, không khác ở yêu cầu kiểm soát trách nhiệm.

Một thiết kế tốt giúp truy từ từng kiện đến phiên tiếp nhận, phiên bản đặt trước, vận đơn, bằng chứng bàn giao và khoản tiền liên quan. Khi thiếu hàng, thừa hàng, quét trùng hoặc mất kết nối, hệ thống vẫn trả lời được: **hàng nào đang ở đâu, ai chịu trách nhiệm, điều kiện nào đã được đồng ý và tiền nào thực sự đã phát sinh**.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis). Tra cứu mô hình sự kiện quan sát, ngữ cảnh nghiệp vụ và các bước nhận, xuất, chuyển giao; dùng để rà yêu cầu nhật ký quét, không dùng thay chính sách chấp nhận hàng của điểm gửi.
2. [GS1 — GS1 Logistic Label Guideline, mục Standards trên trang chính thức](https://www.gs1.org/standards). Tra cứu hướng dẫn nhãn logistics và định danh đơn vị logistics bằng SSCC để phân biệt danh tính kiện với số lượt quét, đồng thời phân tích trường hợp nhãn sai hoặc thay nhãn; SSCC không bắt buộc áp cho mọi mô hình kiện của doanh nghiệp.
3. [UNECE — UN/CEFACT, Multi-Modal Transport Reference Data Model](https://unece.org/trade/uncefact). Tra cứu mô hình tham chiếu dữ liệu vận tải, các bên tham gia, lô hàng và thông tin vận chuyển để rà quan hệ giữa yêu cầu gửi, vận đơn và hàng thực nhận. Đây là căn cứ chuẩn hóa dữ liệu; quy tắc nhận một phần, phí và COD vẫn phải được đơn vị dịch vụ phê duyệt riêng.
