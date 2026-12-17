# Thực hành lập bảng chuyển trạng thái cho đơn giao và hủy từng phần

> **Trọng tâm bài học:** Lập bảng chuyển trạng thái cho từng phần số lượng, nối yêu cầu hủy và sự kiện giao với điều kiện quyết định, bằng chứng và tiền phải hoàn. **Nguyên tắc cốt lõi:** Một phần hàng chỉ có một quyết định hiệu lực khi hủy cạnh tranh bàn giao; mọi lần gửi lại, giao lại và hoàn tiền phải giữ đúng lượng gốc và quyền lợi đã chốt.

## Mục tiêu học tập

- Dựng bảng chuyển có trạng thái nguồn, phạm vi, sự kiện, điều kiện bảo vệ và kết quả khi điều kiện không đạt.
- Tính và đối chiếu lượng đặt, hủy, còn giữ, bàn giao và giao thành công qua từng mốc của đơn tách xử lý.
- Phân biệt yêu cầu hủy, quyết định hủy, nghĩa vụ hoàn và lần thử hoàn bằng các bằng chứng tương ứng.
- Xác định kết quả duy nhất khi hủy và bàn giao cạnh tranh trên cùng phần số lượng, kể cả khi màn hình dùng bản cũ.
- Viết tiêu chí nghiệm thu cho gửi lại, giao lại, hoàn chưa rõ kết quả và đính chính đến muộn mà không tạo thêm hàng hoặc tiền.

## 1. Đích thực hành: một bảng đủ để ra quyết định, không chỉ để đặt tên

Một đơn đặt năm sản phẩm có thể đã giao ba, chấp thuận hủy một và còn một đang giao lại. Nhãn “đang xử lý” không sai hoàn toàn, nhưng không đủ cho nhân viên quyết định còn được hủy phần nào, kho được xuất bao nhiêu hay kế toán phải hoàn bao nhiêu. Bảng chuyển trạng thái phải nối được **sự kiện, phạm vi tác động, điều kiện quyết định và kết quả về lượng–tiền**.

Bài thực hành này yêu cầu xây dựng một bộ đặc tả có thể dùng để trao đổi với vận hành và viết kiểm thử. Sản phẩm cuối gồm:

- Danh mục đối tượng có trạng thái, đơn vị đo và nguồn xác nhận sự kiện.
- Bảng chuyển trạng thái của phần hàng, yêu cầu hủy, giao hàng và khoản hoàn.
- Quy tắc tổng hợp theo dòng và toàn đơn mà không che khuất phần còn mở.
- Nhật ký một đơn qua hai nhóm giao, một lần hủy thành công và một yêu cầu hủy bị từ chối.
- Các bất biến số lượng, tiền và tiêu chí nghiệm thu cho xử lý lặp, cạnh tranh và đến sai thứ tự.

Đây là bài về phân tích nghiệp vụ thương mại điện tử, không phải hướng dẫn xây một máy trạng thái bằng một công nghệ cụ thể. Người học cần bảo vệ lời hứa bán hàng và quyền lợi theo từng dòng trước khi chọn tên trường, bảng dữ liệu hay cách triển khai.

Toàn bộ tên, mã đơn và chính sách dưới đây là dữ kiện giả định phục vụ học tập. Các quy tắc này không được hiểu là chính sách bắt buộc của mọi cửa hàng.

## 2. Bộ dữ kiện dùng chung của ca chính

### 2.1. Đơn, giá và phân bổ đã chốt

Đơn `O-1911` được cửa hàng chấp nhận với các dòng sau. Tiền tệ là VND; các giá trị trong bảng đã bao gồm khoản thuế giả định nếu có. Không bổ sung thuế hay phụ phí ngoài dữ kiện.

| Dòng | Sản phẩm | Số lượng đặt | Đơn giá trước giảm | Thành tiền trước giảm | Giảm cấp đơn phân bổ | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | Túi A | 3 | 200.000 | 600.000 | 60.000 | 540.000 |
| L2 | Bình B | 2 | 150.000 | 300.000 | 30.000 | 270.000 |
| Tổng | | 5 | | 900.000 | 90.000 | 810.000 |

Phí giao đã cam kết là **30.000 đồng cho toàn đơn**, dù kho giao thành hai nhóm. Tổng phải trả lúc chấp nhận là:

```text
900.000 - 90.000 + 30.000 = 840.000 đồng
```

Để theo dõi phần số lượng, dùng các mã logic:

| Phần số lượng | Tiền thực trả mỗi đơn vị | Dự kiến thực hiện |
| :--- | ---: | :--- |
| L1-U1, L1-U2 | 180.000 | Nhóm giao G1 |
| L1-U3 | 180.000 | Nhóm giao G2 |
| L2-U1 | 135.000 | Nhóm giao G1 |
| L2-U2 | 135.000 | Chưa bàn giao; về sau được hủy |

Các mã U1, U2, U3 là đơn vị phân bổ logic, không khẳng định hàng có số sê-ri riêng. Với hàng đồng nhất, thiết kế khác có thể dùng phần số lượng và chứng từ nguồn tương đương, miễn không phân bổ hai lần cùng quyền số lượng.

### 2.2. Chính sách được chốt cho ca

1. Đơn chỉ được chấp nhận khi giữ đủ lượng của cả hai dòng. Ca chính có đủ hàng và giữ thành công cả năm đơn vị.
2. Đây là đơn trả trước. Kho chỉ được bàn giao khi có khoản thu thành công đủ điều kiện theo cam kết. `PAY-01` thu thành công 840.000 đồng trước lần bàn giao đầu tiên.
3. Khách được hủy phần chưa bàn giao cho đối tác vận chuyển. Đã chuẩn bị hoặc đã in nhãn chưa mặc nhiên đồng nghĩa đã bàn giao; phần đó vẫn có thể bị dừng nếu quyết định hủy thắng trước.
4. Quyết định hủy và quyết định bàn giao cùng một phần số lượng phải có thứ tự hiệu lực duy nhất. Không thể cùng chấp thuận cả hai.
5. Hủy từng phần dùng tiền thực trả đã phân bổ tại thời điểm chốt. Không xét lại mức giảm trên hàng còn giữ, không phân bổ lại 90.000 đồng sau hủy.
6. Hủy một bình B làm phát sinh nghĩa vụ hoàn **135.000 đồng**. Phí giao 30.000 đồng không được hoàn trong ca hủy từng phần này.
7. Thả giữ hàng chỉ áp dụng phần đã hủy nhưng chưa bàn giao. Hàng đã giao không quay lại tồn bán chỉ vì có yêu cầu hủy.
8. Không có trả hàng trong dòng sự kiện chính. Nếu khách muốn trả phần đã nhận, đó là hồ sơ hậu mãi riêng; không biến giao thành công thành hủy trước giao.
9. Cửa hàng chọn cửa kết thúc toàn đơn khi mọi phần không hủy đã giao thành công, không còn ngoại lệ thực hiện đang mở và nghĩa vụ hoàn do hủy đã được xử lý thành công. Có thể hiển thị “đã giao đủ phần còn lại, đang hoàn tiền” trước cửa kết thúc này.
10. Gửi lại cùng một yêu cầu với cùng nội dung không tạo thêm đơn, hủy, giữ tồn, thu hoặc hoàn tiền. Cùng mã yêu cầu nhưng nội dung khác phải trả kết quả xung đột.

Nếu thay đổi một chính sách, phải chỉ rõ những hàng chuyển trạng thái và kết quả tiền bị ảnh hưởng. Không âm thầm đổi giả định giữa đề và lời giải.

### 2.3. Các sự kiện cần xử lý

Chuỗi sự kiện đã xác minh của ca chính là:

| Mốc | Sự kiện hoặc yêu cầu |
| :--- | :--- |
| E01 | Chấp nhận `O-1911`, giữ đủ L1 × 3 và L2 × 2 |
| E02 | `PAY-01` thu thành công 840.000 |
| E03 | Kho chuẩn bị G1 gồm L1-U1, L1-U2, L2-U1 |
| E04 | Bàn giao G1 cho đối tác vận chuyển |
| E05 | Yêu cầu `CXL-01` hủy L2-U2 được chấp thuận trước bàn giao |
| E06 | Khách gửi lại `CXL-01` với đúng nội dung cũ |
| E07 | G1 được xác nhận giao thành công |
| E08 | Kho chuẩn bị G2 gồm L1-U3 |
| E09 | Bàn giao G2 có hiệu lực trước yêu cầu hủy cạnh tranh của cùng L1-U3 |
| E10 | `CXL-02` xin hủy L1-U3 được xét sau E09 và bị từ chối |
| E11 | G2 giao không thành công lần đầu, vẫn trong luồng giao lại |
| E12 | `RF-01` hoàn thành công 135.000 cho nghĩa vụ từ `CXL-01` |
| E13 | G2 giao lại thành công |
| E14 | Thông báo cũ “đang vận chuyển G1” đến sau E13 |

Số E biểu diễn thứ tự nghiệp vụ có hiệu lực trong ca, không phải khẳng định mọi thông báo sẽ tới hệ thống theo đúng thứ tự ấy. Phần sau sẽ xét riêng thông báo trùng, đến muộn và bằng chứng mâu thuẫn.

Sau E05 và trước E10, cửa hàng đã phát hành RF-01 cho đúng RO-01 và nhận trạng thái đang xử lý. Đây là dữ kiện bổ sung của nhật ký tiền; trước lúc phát hành, nghĩa vụ đã có nhưng số tiền đang xử lý vẫn bằng 0.

## 3. Đề thực hành: tự dựng trước khi xem lời giải

Hãy bàn giao bảy phần sau bằng đúng dữ kiện trên:

1. Phân loại đối tượng cần trạng thái. Chỉ ra vì sao “đơn bị hủy” không mô tả đúng toàn bộ `O-1911`.
2. Định nghĩa các số lượng đặt, đã hủy, còn giữ, đã bàn giao và đã giao. Nêu số nào lũy kế, số nào là số dư còn hiệu lực.
3. Lập bảng chuyển trạng thái phần hàng. Mỗi hàng có trạng thái nguồn, sự kiện, phạm vi, điều kiện, kết quả chấp thuận và kết quả nếu không đạt điều kiện.
4. Lập bảng yêu cầu hủy và khoản hoàn. Không dùng một trạng thái “đã hủy” để thay cho cả quyết định hủy lẫn kết quả tiền.
5. Đi qua E01–E14. Tại E05, E07, E09 và E13, tính lại lượng theo dòng, tiền phải hoàn và nhãn phù hợp cho khách.
6. Giải thích E06, E10, E11, E14 không được tạo thêm hiệu ứng gì. Viết cách xử lý trường hợp E14 là một bằng chứng đính chính thực sự thay vì thông báo cũ.
7. Viết ít nhất tám tiêu chí nghiệm thu, trong đó có cạnh tranh hủy–bàn giao, hoàn đang chờ và sự kiện giao lặp.

Không cần tạo sơ đồ hay mã chương trình để bắt đầu. Nếu chỉ bàn giao một danh sách nhãn mà không cho biết thao tác nào được phép, điều kiện nào bảo vệ và lượng–tiền thay đổi ra sao, bài làm chưa giải được yêu cầu.

## 4. Lời giải: chọn đúng đối tượng và đơn vị trạng thái

### 4.1. Sáu đối tượng cần phân biệt

| Đối tượng | Câu hỏi trạng thái cần trả lời | Ví dụ ca chính | Không được suy ra từ nhãn đó |
| :--- | :--- | :--- | :--- |
| Cam kết đơn | Cửa hàng nhận và còn phải thực hiện cam kết nào? | Đã chấp nhận; đang xử lý; đã kết thúc theo cửa đã chọn | Đã thu hoặc đã hoàn bao nhiêu |
| Phần số lượng của dòng | Phần hàng này còn chờ, bị hủy hay đã bàn giao/giao? | L2-U2 đã hủy; L2-U1 đã giao | Cả dòng L2 đã hủy hết |
| Nhóm giao và lần giao thử | Kiện nào đã bàn giao, thử giao ra sao? | G2 đang giao lại sau một lần thất bại | Cần xuất thêm một L1-U3 |
| Yêu cầu hủy | Đã nhận yêu cầu hay đã có quyết định? | CXL-01 chấp thuận, CXL-02 từ chối | Khoản hoàn đã thành công |
| Nghĩa vụ hoàn | Cửa hàng còn phải trả lại bao nhiêu vì quyết định nào? | CXL-01 tạo quyền 135.000 | Chỉ cần thử giao dịch một lần là hết nghĩa vụ |
| Giao dịch/lần thử hoàn | Nhà cung cấp đã xử lý lệnh tiền ra sao? | RF-01 chờ rồi thành công | Lượng hàng bị hủy thêm một lần |

Dòng L2 chứa một phần đã giao và một phần đã hủy. Do đó, nhãn tổng hợp có thể là “đã giao phần không hủy; hủy 1/2”, nhưng không được đổi cả L2 thành “đã hủy”. Tương tự, G1 giao xong chưa đủ làm toàn đơn hoàn tất khi G2 còn đang xử lý.

### 4.2. Trạng thái nghiệp vụ và nhãn hiển thị không nhất thiết trùng một-một

Một cấu trúc hợp lý là giữ các sự thật và số lượng có căn cứ, sau đó dựng nhãn theo người xem:

- Khách cần biết đã nhận gì, còn chờ gì và khoản hoàn tiến triển thế nào.
- Kho cần biết phần còn được chuẩn bị/bàn giao, phần đã phải dừng và bằng chứng quyết định.
- Chăm sóc khách hàng cần xem cả yêu cầu bị từ chối cùng lý do, không chỉ kết quả cuối của hàng.
- Đối soát cần số đã thu, nghĩa vụ hoàn, số hoàn đang xử lý và số đã hoàn thành công.

Một nhãn ngắn “giao một phần” không phải hợp đồng dữ liệu đầy đủ. Cần số lượng, phạm vi và trạng thái tiền đi kèm để không gây hiểu nhầm.

## 5. Lời giải: định nghĩa lượng và các bất biến

### 5.1. Từ điển dùng trong bảng

Với mỗi dòng, quy ước:

| Ký hiệu | Ý nghĩa | Loại số | Chú ý |
| :--- | :--- | :--- | :--- |
| Q0 | Lượng được chấp nhận ban đầu | Mốc lịch sử | Không sửa giảm sau hủy |
| C | Lượng đã hủy có hiệu lực trước bàn giao | Lũy kế quyết định hợp lệ | Yêu cầu đang chờ chưa làm C tăng |
| H | Lượng còn giữ hiệu lực nhưng chưa bàn giao | Số dư | Bao gồm phần đang chuẩn bị |
| P | Lượng đã bàn giao cho đối tác | Lũy kế | Giao thất bại hoặc giao thành công không cộng P lần nữa |
| D | Lượng đã giao thành công | Lũy kế | Chỉ tăng theo bằng chứng giao hợp lệ, không tăng theo số thông báo |
| T | Lượng đã bàn giao nhưng chưa giao thành công | Số dư suy ra | Trong ca không có trả về: T = P − D |
| Qcamket | Lượng hiện còn thuộc cam kết không hủy | Suy ra | Qcamket = Q0 − C |

Bảng này chỉ áp dụng trực tiếp cho ca không có trả hàng, không có hủy sau bàn giao và không có mất hàng. Nếu phát sinh hàng trả về hoặc thất lạc, cần thêm lượng, trạng thái và quy tắc tương ứng; không ép chúng vào C hay H chỉ để cân một công thức.

### 5.2. Các kiểm tra bảo toàn

```text
Theo từng dòng trong phạm vi ca chính:
Q0 = C + H + P
0 <= D <= P
T = P - D
Q0 = C + H + T + D
Qcamket = Q0 - C = H + P

Khi kết thúc thực hiện:
H = 0
T = 0
D = Qcamket
```

`P` đã gồm phần giao thành công, nên không cộng đồng thời `P + D` khi kiểm tra bảo toàn. Trạng thái “đang chuẩn bị” nằm trong H, không phải một số lượng cộng thêm bên cạnh H.

Quyết định hủy `q` chỉ hợp lệ trên phần chưa bàn giao và chưa bị hủy. Điều kiện `q ≤ H` là cần nhưng chưa đủ: còn phải chỉ đúng phần hàng, kiểm tra phiên bản hiệu lực và bảo đảm phần ấy chưa được một quyết định đồng thời sử dụng.

Ví dụ H của L1 có thể bằng 1, nhưng một lệnh bàn giao đã thắng cho chính L1-U3. Màn hình cũ vẫn hiển thị H = 1 không cho phép yêu cầu hủy được chấp thuận dựa vào bản cũ.

### 5.3. Bất biến về tiền của ca

```text
Thu thành công ban đầu                   = 840.000
Quyền hoàn do CXL-01                     = 135.000
Quyền hoàn do CXL-02 bị từ chối           = 0
Tổng quyền hoàn hợp lệ của ca chính      = 135.000
Tổng đã hoàn thành công cuối ca          = 135.000
Thu ròng cuối ca                        = 840.000 - 135.000 = 705.000
Giá trị phần hàng không hủy + phí giao   = 540.000 + 135.000 + 30.000 = 705.000
```

Trước khi RF-01 thành công, thu ròng thực tế vẫn là 840.000, đồng thời còn nghĩa vụ hoàn 135.000. Không hiển thị “đã hoàn 135.000” chỉ vì cửa hàng đã chấp thuận hủy. Số “nghĩa vụ hiện tại 705.000” không đồng nghĩa số tiền đang nằm ngoài cửa hàng đã trở về khách.

Phân bổ giảm của L2-U2 là 15.000; tiền thực trả của phần hủy là 150.000 − 15.000 = 135.000. Hoàn 150.000 sẽ trả cả phần giảm chưa từng thu. Chia lại mức giảm 90.000 cho bốn sản phẩm còn lại cũng sai giả định đã chốt của ca.

## 6. Lời giải: bảng chuyển trạng thái phần hàng

Các tên trạng thái dưới đây mô tả **một phần số lượng xác định**, không phải toàn đơn. Hàng “đang chuẩn bị” và “đang chờ chuẩn bị” đều thuộc số dư H.

| Mã | Nguồn | Sự kiện hoặc yêu cầu | Phạm vi | Điều kiện tại thời điểm quyết định | Kết quả hợp lệ và tác động | Nếu không đạt |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| T01 | Chưa có cam kết | Chấp nhận đơn | Toàn bộ lượng được chấp nhận | Đúng bản chụp khách xác nhận; đủ quyền mua và giữ đủ lượng theo chính sách | Tạo cam kết; Q0 và H được ghi nhận đúng một lần | Không tạo cam kết thiếu hàng; trả kết quả không chấp nhận hoặc phương án cần khách đồng ý |
| T02 | Chờ chuẩn bị | Phát hành công việc chuẩn bị | Phần thuộc H | Đơn có hiệu lực; đủ điều kiện tiền; chưa có việc hiệu lực trùng cùng phần | Phần chuyển đang chuẩn bị; H không đổi | Không giao việc; chỉ rõ thiếu điều kiện, không tự thu tiền |
| T03 | Chờ chuẩn bị/đang chuẩn bị | Chấp thuận hủy | q đơn vị chưa bàn giao | Đúng người có quyền; phần còn thuộc H; bản nền không xung đột; hủy thắng trước bàn giao | C tăng q, H giảm q; dừng công việc tương ứng; tạo nghĩa vụ hoàn theo tiền thực trả nếu đã thu | Từ chối hoặc trả xung đột; chưa tạo hoàn, chưa thả giữ |
| T04 | Đang chuẩn bị | Xác nhận bàn giao có hiệu lực | Phần cụ thể của G1/G2 | Đúng hàng và lượng; đủ cửa tiền; phần chưa hủy; bàn giao thắng trước hủy | P tăng q, H giảm q; lưu bằng chứng và nhóm nguồn | Không công nhận bàn giao hợp lệ; nếu có bằng chứng hàng đã rời kho thì mở ngoại lệ, không xóa quyết định hủy |
| T05 | Đã bàn giao/đang vận chuyển | Xác nhận giao thành công | Phần chưa được ghi giao thành công của nhóm | Đúng đơn, nhóm, phần số lượng và nguồn; lượng không vượt phần đã bàn giao | D tăng đúng q chưa ghi; nhóm/phần giao xong | Chờ xác minh nếu thiếu tiền đề; không cộng D tùy ý |
| T06 | Đã bàn giao/đang giao lại | Lần giao thử thất bại | Một lần thử của cùng nhóm | Có kết quả lần thử hợp lệ, hàng chưa được xác nhận nhận trả về kho | Ghi lần thất bại; chuyển luồng giao lại; P, D, C, H không đổi | Giữ trạng thái có căn cứ; không tự tạo lần xuất mới |
| T07 | Đã hủy | Nhận lại yêu cầu hủy cùng định danh và nội dung | Chính quyết định cũ | Tra được kết quả hiệu lực | Trả kết quả cũ; lượng, tiền và thả giữ không đổi | Nếu cùng mã nhưng nội dung khác: xung đột, không sửa quyết định cũ |
| T08 | Đã giao thành công | Nhận lại thông báo giao của cùng tác động | Chính phần đã được ghi nhận | Xác định được đây là tác động cũ | Không tăng D; có thể bổ sung dấu vết nhận tin | Nếu là giao dư thực sự: ngoại lệ vật lý, không che bằng chống lặp |
| T09 | Đã bàn giao/đã giao | Xin hủy trước giao | Chính phần đã qua cửa bàn giao | Không còn đáp ứng chính sách hủy trước bàn giao | Từ chối hủy; giữ P/D; hướng dẫn quy trình phù hợp nếu có | Không tự chuyển sang đã hủy hoặc tự tạo hồ sơ trả chưa được yêu cầu |

T04 không trao quyền “hợp thức hóa” một lần xuất kho sau quyết định hủy đã chốt. Nếu hàng thực sự rời kho sai quy trình, phải lưu cả sự thật vật lý lẫn vi phạm cam kết để xử lý thu hồi/đối soát. Không sửa lịch sử chỉ để bảng trông đẹp.

### 6.1. Tách yêu cầu, quyết định và sự kiện

“Khách bấm hủy” là yêu cầu. “Hủy được chấp thuận” là quyết định có hiệu lực. “Kho đã dừng phần chuẩn bị” và “hạn mức giữ tồn đã được giải phóng” là tác động cần bằng chứng thực hiện.

Bảng chuyển phải cho biết tác động nào được bảo đảm cùng quyết định, tác động nào được thực hiện sau và cách theo dõi khi chưa xong. Trong ca học, việc làm C tăng và H giảm thuộc cùng một quyết định nghiệp vụ; nếu thông báo đến kho chậm thì phải hiện công việc dừng đang chờ, không cho phép bàn giao phần đã hủy trong thời gian chờ ấy.

Không để giao diện trả “đang tiếp nhận yêu cầu” nhưng phần sau lại coi hủy thành công. Cũng không trả “đã hủy” cho khách nếu quyết định chưa qua điều kiện cạnh tranh.

### 6.2. Một thiết kế chuyển trạng thái có thể kiểm chứng

Ví dụ bản ghi quyết định của E05:

```json
{
  "decisionId": "DEC-CXL-01",
  "requestId": "CXL-01",
  "orderId": "O-1911",
  "orderLineId": "L2",
  "quantityScope": ["L2-U2"],
  "decision": "ACCEPTED",
  "reason": "CANCELLATION_BEFORE_HANDOVER",
  "acceptedQuantity": 1,
  "effects": {
    "cancelledQuantityDelta": 1,
    "heldQuantityDelta": -1,
    "refundObligationId": "RO-01",
    "refundAmountVnd": 135000,
    "shippingRefundVnd": 0
  },
  "priceSnapshotRef": "O-1911-PRICE-1",
  "effectiveDecisionSequence": 5
}
```

Đây là mẫu đầu ra nghiệp vụ để thảo luận, không phải schema API bắt buộc. Khi triển khai, cần bổ sung các trường kiểm soát và bảo mật phù hợp, nhưng không được làm mất quan hệ giữa yêu cầu, phần số lượng, quyết định và quyền hoàn.

### 6.3. Sơ đồ hai đường đi của cùng phần số lượng

Sơ đồ mô tả phần hàng thuộc ca trả trước, đã giữ nhưng chưa bàn giao. Các nhánh hủy và bàn giao loại trừ nhau trên cùng đơn vị; sơ đồ không thay thế điều kiện chi tiết của T03–T06.

```mermaid
flowchart TD
    A["Phần được giữ, chưa bàn giao"] --> B{"Quyết định hiệu lực nào thắng?"}
    B -- "Hủy hợp lệ" --> C["Đã hủy: C tăng, H giảm"]
    B -- "Bàn giao hợp lệ" --> D["Đã bàn giao: P tăng, H giảm"]
    C --> E["Nghĩa vụ hoàn theo tiền thực trả"]
    E --> F["Lần thử hoàn đang xử lý"]
    F -- "Thành công có căn cứ" --> G["Đã hoàn, nghĩa vụ được đáp ứng"]
    F -- "Thất bại cuối đã xác minh" --> K["Lần thử kết thúc, nghĩa vụ còn mở"]
    K -- "Đủ điều kiện thay thế" --> E
    F -- "Chưa rõ kết quả" --> J["Đối soát và giữ ngăn chi trùng"]
    J -- "Có bằng chứng kết quả" --> F
    D --> H{"Kết quả lần thử giao?"}
    H -- "Chưa giao thành công" --> I["Giao lại cùng nhóm, không xuất thêm"]
    I --> H
    H -- "Thành công có căn cứ" --> L["Đã giao: D tăng đúng một lần"]
```

Thông báo lặp không đi lại một mũi tên tạo tác động mới. Ví dụ RF-01 thành công phát lại vẫn ở G với tổng hoàn 135.000; lần giao thất bại G2 chỉ tạo diễn tiến dưới I, không quay về A để xin xuất thêm hàng. Hàng trả về hoặc mất hàng không có trong ca này và cần đường xử lý riêng, không ép vào nhánh giao lại.

## 7. Lời giải: bảng yêu cầu hủy và khoản hoàn

### 7.1. Vòng đời yêu cầu hủy

| Nguồn của yêu cầu | Sự kiện/điều kiện | Đích | Điều được cam kết | Tác động không được tự tạo |
| :--- | :--- | :--- | :--- | :--- |
| Chưa ghi nhận | Tiếp nhận mã và nội dung hợp lệ | Đã nhận | Sẽ có kết quả xử lý hoặc trạng thái chờ rõ ràng | Chưa hủy lượng, chưa hoàn tiền |
| Đã nhận/đang xét | Chưa có quyết định cạnh tranh và mọi điều kiện hợp lệ | Chấp thuận | Chính phần số lượng được hủy có hiệu lực | Không tự tăng lượng nếu nhận lại tin |
| Đã nhận/đang xét | Phần đã bàn giao thắng trước | Từ chối | Không thay đổi cam kết thực hiện của phần đó | Không tạo nghĩa vụ hoàn do hủy |
| Đã nhận/đang xét | Không xác định được trạng thái hiệu lực | Cần xác minh | Chưa có kết luận hủy thành công | Không đoán rằng lỗi mạng là hủy thất bại để cho thao tác trùng |
| Chấp thuận/từ chối | Gửi lại cùng mã, cùng nội dung | Giữ kết quả cũ | Người gọi nhận lại cùng quyết định | Không tạo quyết định mới |
| Bất kỳ trạng thái có mã cũ | Cùng mã, nội dung khác | Xung đột yêu cầu | Bảo vệ nghĩa gốc của định danh | Không dùng nội dung mới ghi đè quyết định cũ |

`CXL-02` chỉ bị từ chối theo chính sách hủy trước bàn giao. Điều đó không tự động phủ nhận quyền hậu mãi khác nếu chính sách có cho phép; nhưng muốn trả hàng phải có yêu cầu và điều kiện của luồng ấy.

### 7.2. Nghĩa vụ hoàn không phải một lần thử hoàn

| Đối tượng và nguồn | Sự kiện | Đích | Điều kiện và kết quả |
| :--- | :--- | :--- | :--- |
| Nghĩa vụ chưa tồn tại | DEC-CXL-01 chấp thuận | Còn phải hoàn 135.000 | Liên kết L2-U2, giá chốt và PAY-01; chỉ phát sinh một lần |
| Nghĩa vụ còn dư, chưa có lần thử chiếm quyền | Phát hành RF-01 | Đang xử lý 135.000 | Đủ dư địa khoản thu và quyền hoàn; dành đúng hạn mức cho RF-01 |
| RF-01 đang xử lý | Nhà cung cấp xác nhận thành công có căn cứ | RF-01 thành công; nghĩa vụ được đáp ứng | Ghi đã hoàn 135.000; phần đang xử lý về 0; không hủy thêm lượng |
| RF-01 đang xử lý | Kết quả cuối cùng xác nhận thất bại | Lần thử thất bại; nghĩa vụ còn mở | Sau đối soát mới giải phóng phần hạn mức dành cho lần thử để xử lý tiếp |
| RF-01 đang xử lý | Hết thời gian chờ nhưng kết quả chưa rõ | Chưa rõ kết quả | Giữ ngăn chi trùng; tra cứu/đối soát, không coi timeout là thất bại cuối cùng |
| RF-01 thành công | Thông báo thành công lặp | Không đổi | Tổng đã hoàn vẫn 135.000; không phát hành lần mới |

Cửa hoàn mới phải kiểm tra cả hai phía: **còn quyền hoàn theo quyết định và còn khả năng hoàn trên khoản thu nguồn**. Chỉ kiểm tra tổng 840.000 đã thu không đủ để ngăn hoàn cùng L2-U2 hai lần.

Một lần thử thất bại kết thúc vòng đời của lần thử ấy, không tự kết thúc nghĩa vụ. Nếu dùng lần thử thay thế, phải có quan hệ về cùng RO-01 và chính sách kiểm tra kết quả cũ, không dùng một nghĩa vụ giả mới để bỏ qua kiểm soát.

## 8. Ví dụ hoàn chỉnh: bảng chuyển và nhật ký của O-1911

Sản phẩm mẫu dùng đầu vào và chính sách ở mục 2, các quy tắc T01–T09 và bản ghi DEC-CXL-01 ở mục 6. Ba bảng dưới đây là đầu ra đối chiếu từ chấp nhận đơn đến kết thúc hàng và tiền; chúng cho phép kiểm lại cả kết quả lẫn lý do chuyển, thay vì chỉ nhìn nhãn cuối.

### 8.1. Nhật ký lượng theo dòng

Trong bảng, mỗi ô dòng là `C / H / P / D`. Q0 của L1 luôn bằng 3; Q0 của L2 luôn bằng 2.

| Sau mốc | L1: C/H/P/D | L2: C/H/P/D | Điều vừa thay đổi |
| :--- | :--- | :--- | :--- |
| E01 | 0/3/0/0 | 0/2/0/0 | Chấp nhận và giữ đủ năm đơn vị |
| E02 | 0/3/0/0 | 0/2/0/0 | Tiền thu thành công; không làm lượng giao tăng |
| E03 | 0/3/0/0 | 0/2/0/0 | Chuẩn bị G1; phần chuẩn bị vẫn trong H |
| E04 | 0/1/2/0 | 0/1/1/0 | Bàn giao G1 gồm hai túi và một bình |
| E05 | 0/1/2/0 | 1/0/1/0 | Hủy đúng bình B chưa bàn giao; thả một giữ B |
| E06 | 0/1/2/0 | 1/0/1/0 | Gửi lại không tạo tác động mới |
| E07 | 0/1/2/2 | 1/0/1/1 | G1 giao thành công ba đơn vị |
| E08 | 0/1/2/2 | 1/0/1/1 | Chuẩn bị G2; chưa bàn giao thêm |
| E09 | 0/0/3/2 | 1/0/1/1 | G2 bàn giao trước; phần cuối của L1 rời H |
| E10 | 0/0/3/2 | 1/0/1/1 | Từ chối hủy L1-U3, không hủy thêm |
| E11 | 0/0/3/2 | 1/0/1/1 | Giao thử G2 thất bại; chưa trả về kho, chưa giao thành công |
| E12 | 0/0/3/2 | 1/0/1/1 | Hoàn tiền không thay lượng hàng |
| E13 | 0/0/3/3 | 1/0/1/1 | G2 giao thành công; phần không hủy đã giao đủ |
| E14 | 0/0/3/3 | 1/0/1/1 | Thông báo vận chuyển cũ không làm lùi kết quả giao |

Kiểm tra tại E05:

```text
L1: 3 = 0 + 1 + 2
L2: 2 = 1 + 0 + 1
Toàn đơn: 5 = hủy 1 + còn giữ 1 + đã bàn giao 3
```

Kiểm tra cuối ca:

```text
L1: Qcamket = 3 - 0 = 3; D = 3
L2: Qcamket = 2 - 1 = 1; D = 1
Toàn đơn: đặt 5; hủy 1; đã giao 4; còn phải giao 0
```

Không viết “giao thiếu một bình” khi bình ấy đã hủy hợp lệ. Tuy nhiên, vẫn phải giữ lượng đặt gốc 2 của L2 để giải thích khách đã chọn gì, vì sao chỉ nhận một và nhận lại bao nhiêu tiền.

### 8.2. Nhật ký tiền

| Giai đoạn | Thu thành công | Quyền hoàn do hủy đã chốt | Đang xử lý hoàn | Hoàn thành công | Thu ròng thực tế | Diễn giải |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| Sau E02 | 840.000 | 0 | 0 | 0 | 840.000 | Khách đã trả tổng gốc |
| Sau E05, trước phát hành RF-01 | 840.000 | 135.000 | 0 | 0 | 840.000 | Còn phải hoàn 135.000, chưa phải đã hoàn |
| RF-01 đang xử lý | 840.000 | 135.000 | 135.000 | 0 | 840.000 | Cùng quyền đã được dành cho RF-01, không chi lại |
| Sau E10 | 840.000 | 135.000 | 135.000 | 0 | 840.000 | CXL-02 bị từ chối không tăng quyền hoàn |
| Sau E12 | 840.000 | 135.000 | 0 | 135.000 | 705.000 | Quyền RO-01 đã được đáp ứng |
| Sau E13–E14 | 840.000 | 135.000 | 0 | 135.000 | 705.000 | Không có khoản tiền mới chỉ vì giao lại hoặc nhận tin cũ |

“Quyền hoàn đã chốt” trong bảng là giá trị lịch sử của nghĩa vụ, không phải dư còn phải hoàn. Sau E12, nghĩa vụ lịch sử vẫn là 135.000, còn **dư phải hoàn bằng 0**. Đây là lý do tên cột và đơn vị phải rõ ràng.

Mốc phát hành RF-01 nằm sau E05 và trước E10 trong giả định của bảng tiền. Nếu chưa có bằng chứng phát hành, phải giữ cột đang xử lý bằng 0 và hiển thị còn phải hoàn; không bịa trạng thái “đang xử lý” từ riêng quyết định hủy.

### 8.3. Nhãn tổng hợp phù hợp theo mốc

| Mốc | Nội dung nên cho khách thấy | Thông tin vận hành cần giữ |
| :--- | :--- | :--- |
| E02 | Đã xác nhận, đã thanh toán; đang chuẩn bị năm sản phẩm | Giữ đủ lượng, chưa bàn giao |
| E05 | Đã hủy một bình; ba sản phẩm đang giao, một túi chờ xử lý; sẽ hoàn 135.000 theo tiến độ riêng | Hủy L2-U2, G1 có hiệu lực, L1-U3 còn được xử lý |
| E07 | Đã nhận ba; đã hủy một; còn một túi chưa giao; khoản hoàn hiển thị đúng trạng thái tiền | Không đóng toàn đơn vì G2 chưa xong |
| E09–E10 | Một túi còn lại đã bàn giao, không hủy được theo cửa trước giao | Lưu CXL-02 từ chối và căn cứ E09; không tạo hoàn 180.000 |
| E11 | Một túi đang được giao lại | Cùng G2, thêm lần thử; không phát hành thêm lượng hàng |
| E12 | Đã hoàn 135.000; một túi còn đang giao lại | Tiền hoàn đã xong, thực hiện chưa xong |
| E13 | Đã giao đủ bốn sản phẩm không hủy; một bình đã hủy; đã hoàn 135.000 | Mọi cửa kết thúc của ca đã đạt |

Nếu đảo E12 và E13, sau giao đủ phải hiển thị “đã giao đủ phần không hủy, còn hoàn 135.000 đang xử lý” và chưa chốt kết thúc toàn đơn theo chính sách ca. Không cần mở lại lượng giao, cũng không được che khoản hoàn bằng một nhãn “hoàn tất”.

### 8.4. Vì sao chọn cấu trúc này?

- **Giữ Q0 bất biến:** cần giải thích lời hứa và giá trị hủy, không biến đơn từng đặt năm món thành một đơn chưa từng có món thứ năm.
- **Đặt chuyển tại phần số lượng:** cùng L2 chứa một bình giao và một bình hủy; quyết định cấp cả dòng sẽ làm mất một trong hai sự thật.
- **Tách nhóm giao khỏi lần thử:** thất bại giao G2 là thêm diễn tiến của chính G2, không phải một lần được phép xuất thêm L1-U3.
- **Tách quyết định hủy khỏi kết quả hoàn:** giúp trả lời đúng khách đang chờ quyết định, đang chờ chi tiền hay đã được hoàn; đồng thời ngăn chi hai lần khi kết quả chưa rõ.
- **Tổng hợp bằng cửa đã công bố:** trạng thái toàn đơn có ý nghĩa thống nhất, không phải mỗi màn hình tự chọn trạng thái dòng “lớn nhất” hoặc “mới nhất”.

Nhánh biên ngay trong ca là giao đủ trước khi RF-01 có kết quả: bộ lượng cuối vẫn đúng, nhưng bản bàn giao phải ghi **còn nghĩa vụ 135.000 và chưa qua cửa kết thúc**. Nếu lần thử sau đó thất bại cuối cùng, giữ nghĩa vụ RO-01 mở, xác minh kết quả cũ trước khi lập lần thay thế; không chuyển RF-01 từ thất bại thành thành công để ép đơn đóng. Nhánh hủy thắng thay cho E09 được tính riêng ở mục 9.1, không cộng vào ca chính.

## 9. Quy tắc cạnh tranh, lặp và sự kiện đến muộn

### 9.1. Hai kết quả hợp lệ của cạnh tranh hủy–bàn giao

Với L1-U3, xét cùng một phiên bản chưa bàn giao:

| Kết quả hiệu lực | Hủy | Bàn giao | Lượng cuối liên quan | Tiền |
| :--- | :--- | :--- | :--- | :--- |
| Nhánh H: hủy thắng trước | Chấp thuận | Không được bàn giao theo cam kết cũ | L1 tăng C thêm 1, giảm H 1; P của L1 dừng ở 2 | Có quyền hoàn thêm 180.000 |
| Nhánh G: bàn giao thắng trước | Từ chối hủy trước giao | Chấp thuận | L1 tăng P thêm 1, giảm H 1; C của L1 không đổi | Không tạo quyền hoàn do yêu cầu hủy ấy |

Ca chính chọn **nhánh G**. Không cộng thêm khoản hoàn 180.000 của nhánh H vào kết quả chính 135.000.

Nếu chọn nhánh H để tự luyện, tổng quyền hoàn của đơn sẽ là 315.000, thu ròng sau hoàn là 525.000, hàng giao còn hai túi và một bình trị giá 495.000 cộng phí 30.000. Đây là một nhánh thay thế, không phải sự kiện diễn ra sau E09 của ca chính.

Để phân tích đủ yêu cầu, cần nêu bên nào ra quyết định, bằng chứng nào xác định thứ tự và kết quả trả về khi bản nền cũ. Chỉ viết “khóa đồng thời” không thay cho các câu trả lời nghiệp vụ ấy.

### 9.2. Chống lặp ở tác động nghiệp vụ

| Tin nhận lại | Khóa/phạm vi cần đối chiếu | Kết quả đúng |
| :--- | :--- | :--- |
| CXL-01 cùng nội dung | Yêu cầu, đơn, dòng và phần lượng | Trả DEC-CXL-01; C không tăng, H không giảm thêm |
| CXL-01 nhưng đổi từ L2-U2 sang L1-U3 | Định danh và dấu nội dung gốc | Báo xung đột, không thực hiện nội dung mới |
| Thông báo thu PAY-01 phát lại bằng mã thông báo khác | Giao dịch nguồn, tài khoản liên quan, đơn và tác động thu | Tổng thu vẫn 840.000 |
| RF-01 thành công phát lại | Giao dịch hoàn nguồn và RO-01 | Tổng hoàn vẫn 135.000 |
| G1 giao thành công phát lại | Nhóm giao, phần lượng và kết quả giao hiệu lực | D không tăng thêm ba |
| G2 giao thất bại được thông báo hai lần | Lần thử và kết quả của lần đó | Một lần thất bại, không sinh thêm xuất kho hoặc tự tăng phí |

Hai lần thanh toán thực sự khác nhau không được gộp chỉ vì cùng số tiền; nếu khách bị thu thêm thật, đó là ngoại lệ phải xử lý. Tương tự, giao dư thực sự không được bỏ qua chỉ vì trông giống một thông báo trùng.

### 9.3. Muộn không đồng nghĩa vô giá trị

E14 là thông báo cũ về G1. Vì đã có bằng chứng giao G1 thành công, một trạng thái vận chuyển trước đó không được ghi đè trạng thái mới.

Nhưng giả sử đối tác gửi đính chính có xác thực: xác nhận “giao thành công” trước đó gắn nhầm đơn. Đây không còn là tin cũ vô hại. Cần:

1. Liên kết đính chính tới đúng bằng chứng, đơn, nhóm và phần lượng bị ảnh hưởng.
2. Giữ bản ghi cũ cùng lý do đính chính, không xóa dấu vết.
3. Mở ngoại lệ và xác định nghĩa vụ giao còn tồn tại theo quyết định mới có thẩm quyền.
4. Điều chỉnh chỉ tiêu và nhãn sau xác minh; không tự xuất lại hàng hoặc tạo hoàn chỉ từ một chuỗi trạng thái.

Tương tự, nếu xác nhận giao đến trước bằng chứng bàn giao, có thể giữ sự kiện chờ liên kết/xác minh. Không tự tạo một lần bàn giao giả và cũng không xóa sự kiện để tránh đối soát. Bảng chuyển phải chỉ rõ đường chờ tiền đề, người chịu trách nhiệm và điều kiện giải quyết.

### 9.4. Nhánh độc lập: hai người cùng mua đơn vị tồn cuối

Xét riêng mặt hàng Z chỉ còn một đơn vị khả dụng bán, giá thực trả 240.000 đồng, không phí. Khách A và B cùng yêu cầu mua một đơn vị; chính sách chỉ chấp nhận đơn khi giữ hàng thắng. Nhánh này không cộng vào lượng hoặc tiền của O-1911.

| Sự kiện | Điều kiện và quyết định | Kết quả bắt buộc |
| :--- | :--- | :--- |
| A thắng quyền giữ cuối | Đúng phạm vi kho và lượng khả dụng | Chấp nhận đơn A, giữ đúng 1; B không có cam kết đã chấp nhận |
| B không giữ được | Đơn vị cuối đã thuộc giữ hiệu lực của A | Trả không chấp nhận hoặc đề xuất phương án khác cần B đồng ý; không ghi đơn B là chờ giao có hàng |
| A gửi lại cùng yêu cầu | Cùng định danh và nội dung | Vẫn một đơn và một giữ, không giữ âm thêm một đơn vị |
| Khoản thu 240.000 của B tới muộn do một lần thử đã bắt đầu | Xác minh đây là khoản thu thật nhưng B không có giữ/cam kết hợp lệ | Mở ngoại lệ tiền và nghĩa vụ xử lý hoàn 240.000 theo chính sách ca; không chiếm giữ của A hoặc tự hứa giao cho B |

Tiêu chí nghiệm thu là tổng giữ hiệu lực không vượt 1; cùng yêu cầu A không tạo đơn thứ hai; khoản thu B lặp không tạo nghĩa vụ hoàn thứ hai. Trạng thái “đã thanh toán” của B không đủ để vượt cửa chấp nhận hàng. Nếu A hủy về sau, đơn vị được thả phải đi qua một quyết định cấp hàng mới; không tự phục hồi đơn B chỉ vì trước đó đã nhận tiền.

## 10. Mẫu bảng bàn giao cuối cùng

Một hàng chuyển trạng thái tốt trả lời được câu hỏi “nếu người kiểm thử chỉ có hàng này và dữ kiện đầu vào thì họ có quyết định được kết quả không?”. Mẫu dưới đây có thể dùng khi tự làm bài:

| Trường | Nội dung cần điền |
| :--- | :--- |
| Mã quy tắc và phiên bản | Định danh ổn định để nối với tiêu chí nghiệm thu |
| Đối tượng và phạm vi | Đơn, dòng, phần lượng, nhóm giao, yêu cầu hay khoản hoàn |
| Trạng thái nguồn có ý nghĩa | Không chỉ mã, mà cả điều kiện dữ liệu tương ứng |
| Sự kiện/yêu cầu và nguồn tin | Ai yêu cầu, ai xác nhận, bằng chứng nào đáng tin |
| Điều kiện bảo vệ | Quyền, phần lượng, tiền, phiên bản, cửa hủy và quyết định cạnh tranh |
| Kết quả chấp thuận | Trạng thái đích, số lượng/tiền thay đổi, nghĩa vụ phát sinh |
| Kết quả không chấp thuận | Từ chối, xung đột, chờ xác minh hay cần bù trừ |
| Chống lặp và đến muộn | Định danh tác động, kết quả trả lại, quy tắc thứ tự/đính chính |
| Bằng chứng cần lưu | Quan hệ tới bản giá, nhóm giao, khoản thu/hoàn và quyết định |
| Hiển thị và thao tác còn được phép | Khách, kho, chăm sóc khách hàng, đối soát |

Với O-1911, bản tóm tắt đầu ra cuối là:

> Đặt năm đơn vị, giữ thành công cả năm; PAY-01 thu 840.000. G1 giao hai túi và một bình; CXL-01 hủy một bình chưa bàn giao, RO-01 là 135.000. G2 bàn giao trước CXL-02 nên yêu cầu hủy túi còn lại bị từ chối. Một lần giao thử thất bại không tạo thêm xuất kho; G2 sau đó giao thành công. RF-01 hoàn thành công 135.000. Kết quả: giao bốn, hủy một, còn giao không, thu ròng 705.000; không còn nghĩa vụ hoàn do hủy của ca.

Đằng sau tóm tắt phải có các bảng nguồn. Không dùng đoạn văn này thay cho bảng phần lượng, quyết định cạnh tranh hoặc bằng chứng tiền.

## 11. Tiêu chí nghiệm thu có thể dùng trực tiếp

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | O-1911 giữ đủ năm đơn vị, Q0 = 5 | Chấp nhận gửi lại cùng yêu cầu gốc | Vẫn một cam kết, tổng giữ không tăng thành mười |
| AC02 | PAY-01 đã thu thành công 840.000 | Nhận lại thông báo cùng giao dịch | Tổng thu vẫn 840.000, không tạo cửa bàn giao mới cho cùng phần |
| AC03 | G1 chỉ đang chuẩn bị | Nhân viên mở bảng lượng | H vẫn gồm phần G1, P và D chưa tăng |
| AC04 | L2-U2 chưa bàn giao và còn giữ hợp lệ | CXL-01 được chấp thuận | L2 có C = 1, H = 0, P = 1; phát sinh RO-01 135.000, không hoàn phí |
| AC05 | DEC-CXL-01 đã có hiệu lực | Gửi lại CXL-01 cùng nội dung | Trả cùng quyết định; không thả giữ hoặc tạo quyền hoàn lần hai |
| AC06 | CXL-01 gắn L2-U2 | Cùng mã gửi nội dung xin hủy L1-U3 | Trả xung đột, không làm thay đổi quyết định gốc |
| AC07 | G1 đã bàn giao ba đơn vị | Xác nhận giao hợp lệ | D của L1 tăng 2, L2 tăng 1; G2 vẫn chưa xong |
| AC08 | Hủy và bàn giao cạnh tranh L1-U3 | Bàn giao có hiệu lực trước | CXL-02 bị từ chối; P của L1 là 3; không phát sinh hoàn 180.000 |
| AC09 | Cùng bản nền nhưng hủy có hiệu lực trước trong nhánh thay thế | Lệnh bàn giao cũ tới sau | Không bàn giao hợp lệ phần đã hủy; không đồng thời cộng cả C và P cho cùng đơn vị |
| AC10 | G2 đã bàn giao một túi | Lần giao thử thất bại | Không xuất thêm, không tăng D, không tăng phí; còn một túi trong luồng giao lại |
| AC11 | RF-01 đang chờ cho RO-01 135.000 | Có yêu cầu phát lệnh hoàn mới cùng quyền | Không chi trùng; giữ theo dõi RF-01 và số tiền đang dành |
| AC12 | RF-01 thành công | Nhận lại thông báo thành công | Tổng hoàn vẫn 135.000; C không đổi |
| AC13 | Bốn phần không hủy đã giao, hoàn còn chờ | Dựng trạng thái tổng đơn theo chính sách ca | Thực hiện đã xong nhưng chưa qua cửa kết thúc toàn đơn; còn khoản hoàn hiển thị rõ |
| AC14 | G1 đã giao thành công | Tin vận chuyển cũ đến muộn | Không làm lùi giao thành công hoặc giảm D |
| AC15 | Có đính chính giao nhầm đã xác thực | Đối soát xác định bằng chứng cũ sai | Giữ lịch sử, xử lý quyết định đính chính và nghĩa vụ còn lại; không bỏ tin chỉ vì đến sau |
| AC16 | Cuối ca chính | Đối chiếu theo dòng và tiền | Q0 = 5, C = 1, D = 4, H = 0, thu 840.000, hoàn 135.000, thu ròng 705.000 |

Các tiêu chí này phải kiểm tra được trên cùng định danh đối tượng. Một báo cáo tổng tiền đúng không bù được việc L2-U2 bị hoàn hai lần nhưng một phần khác thiếu hoàn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Một dòng bị hủy một đơn vị thì chuyển toàn dòng thành đã hủy | Bình L2-U1 đã giao bị biến mất khỏi cam kết và báo cáo | Giữ phần lượng và tổng hợp “giao 1, hủy 1” |
| Trừ hủy khỏi Q0 | Không còn bằng chứng khách từng đặt hai bình | Giữ Q0, tăng C; tính lượng cam kết còn lại bằng Q0 − C |
| In nhãn được coi là bàn giao | Khách bị từ chối hủy dù kho vẫn có thể dừng | Chốt cửa bàn giao bằng bằng chứng đã công bố; chuẩn bị vẫn thuộc H |
| Giao thất bại được đưa về chờ xuất kho | Kho có thể xuất thêm hàng trong khi kiện cũ vẫn lưu thông | Theo dõi lần thử dưới cùng nhóm giao và giữ P |
| Cộng P và D vào cùng phương trình như hai tập rời | Báo cáo vượt lượng đặt dù không giao dư | D là phần con của P; dùng T = P − D khi cần tập rời |
| Chấp thuận hủy là ghi tiền đã hoàn | Khách được báo đã nhận tiền dù lệnh chưa chạy | Tách RO, RF và số đã hoàn thành công |
| Timeout RF-01 là phát lệnh mới ngay | Cả hai lệnh có thể cùng thành công | Giữ trạng thái chưa rõ, đối soát trước khi cho lần thay thế |
| Chỉ so mã thông báo để chống lặp | Mã thông báo mới vẫn cộng lại cùng một giao dịch | So cả định danh nguồn và tác động nghiệp vụ |
| Lấy trạng thái dòng được cập nhật gần nhất làm toàn đơn | G1 đã giao làm toàn đơn hoàn tất quá sớm hoặc tin cũ làm lùi đơn | Tổng hợp theo lượng, nghĩa vụ và cửa kết thúc |
| Hoàn giá niêm yết 150.000 cho bình B | Trả thêm 15.000 chưa từng thu | Dùng tiền thực trả phân bổ 135.000, phí theo chính sách riêng |
| Cho cả hủy lẫn bàn giao thành công vì đọc cùng trạng thái cũ | Cùng đơn vị vừa hủy, vừa giao, vừa được hoàn | Có một thứ tự quyết định hiệu lực và kết quả xung đột rõ ràng |
| Bỏ mọi tin đến muộn | Có thể bỏ cả đính chính giao nhầm thật | Phân biệt tin cũ lặp với bằng chứng đính chính cần xác minh |

## Bài thực hành

Các bài dưới đây độc lập với O-1911 và độc lập với nhau. Không cộng số tiền hoặc số lượng của chúng vào ca chính.

### Bài 1: tìm dòng chuyển không bảo toàn lượng

Đơn P1 có một dòng đặt 4 đơn vị, mỗi đơn vị thực trả 100.000, không phí. Đã bàn giao 2, trong đó giao thành công 1; còn giữ chưa bàn giao 2. Khách xin hủy 1 trong phần chưa bàn giao và được chấp thuận. Chưa phát lệnh hoàn, nhưng đã thu đủ 400.000.

Một bản thiết kế cập nhật `Q0 = 3`, `C = 1`, `H = 1`, `P = 2`, `D = 1`, nhãn “đã giao một phần, đã hoàn 100.000”.

Yêu cầu:

1. Chỉ ra hai lỗi độc lập trong bản thiết kế.
2. Viết bộ lượng đúng và một phương trình bảo toàn.
3. Nêu nhãn tiền đúng và số tiền ròng thực tế lúc này.

<details>
<summary>Tự đối chiếu bài 1</summary>

Q0 phải giữ 4; chỉ C tăng từ 0 lên 1 và H giảm từ 2 xuống 1. Bộ đúng là Q0 = 4, C = 1, H = 1, P = 2, D = 1; T = 1. Kiểm tra 4 = 1 + 1 + 2, hoặc 4 = 1 hủy + 1 giữ + 1 đang giao + 1 đã giao.

Nhãn “đã hoàn” sai vì mới có quyết định hủy, chưa có giao dịch hoàn thành công. Phải thể hiện còn phải hoàn 100.000; thu ròng thực tế vẫn 400.000. Sau khi hoàn thành công mới còn 300.000, tương ứng ba đơn vị không hủy.

</details>

### Bài 2: cùng một cửa cạnh tranh nhưng hai nhánh

Đơn P2 có hai sản phẩm cùng một dòng, mỗi sản phẩm thực trả 220.000, đã thu 440.000, không phí. Một đã giao. Sản phẩm còn lại đang chuẩn bị, chưa bàn giao. Khách gửi yêu cầu hủy H2 đúng lúc kho gửi xác nhận bàn giao G2. Chính sách giống ca chính: hủy chỉ trước bàn giao, không có trả hàng trong bài.

Yêu cầu lập hai hàng kết quả thay thế, một hàng hủy thắng và một hàng bàn giao thắng. Với mỗi hàng, ghi C/H/P/D ngay sau quyết định, nghĩa vụ hoàn và thao tác không được chấp thuận. Có được cộng kết quả của hai hàng không?

<details>
<summary>Tự đối chiếu bài 2</summary>

Trước cạnh tranh: C = 0, H = 1, P = 1, D = 1, Q0 = 2.

| Nhánh | C/H/P/D ngay sau quyết định | Quyền hoàn | Kết quả còn lại |
| :--- | :--- | ---: | :--- |
| Hủy thắng | 1/0/1/1 | 220.000 | Không cho bàn giao phần đã hủy theo lệnh cũ |
| Bàn giao thắng | 0/0/2/1 | 0 | Từ chối H2 theo cửa hủy trước giao; một phần đang vận chuyển |

Hai hàng là các kết cục loại trừ nhau cho cùng phần số lượng. Không được cộng P = 2 của nhánh sau với C = 1 của nhánh trước, vì sẽ dùng cùng sản phẩm cho hai quyết định trái nhau. Nếu đã hủy thắng mà có bằng chứng vật lý cho thấy kiện vẫn rời kho, mở ngoại lệ và giữ lịch sử, không tự chọn lại nhánh để che sai sót.

</details>

### Bài 3: đã giao đủ nhưng chưa đóng được đơn

Đơn P3 đặt hai món khác dòng: X thực trả 300.000 và Y thực trả 180.000; phí chung 20.000. Đã thu 500.000. Y bị hủy trước bàn giao, không hoàn phí và không xét lại giá X. X đã giao thành công. Quyền hoàn Y là 180.000, lệnh R3 đang chờ, chưa có kết quả cuối cùng. Cửa kết thúc giống O-1911: phải xử lý xong nghĩa vụ hoàn do hủy.

Khách tải lại trang, một nhân viên bấm “hoàn lại” lần nữa và đối tác gửi thông báo giao X lặp.

Yêu cầu:

1. Ghi trạng thái thực hiện, trạng thái tiền và trạng thái kết thúc toàn đơn.
2. Tính thu ròng thực tế lúc R3 đang chờ và sau khi R3 thành công.
3. Nêu tác động của hai thao tác lặp.
4. Nếu R3 chỉ timeout, có được kết luận thất bại để phát lệnh mới không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Phần không hủy đã giao đủ: một X giao, một Y hủy, không còn phải giao. Tiền còn quyền hoàn 180.000 đang được R3 xử lý, chưa thể báo đã hoàn. Toàn đơn chưa qua cửa kết thúc đã chọn dù thực hiện hàng đã xong.

Thu ròng lúc chờ vẫn 500.000. Sau thành công: 500.000 − 180.000 = 320.000, bằng X 300.000 cộng phí 20.000. Tải lại trang không tạo tác động; bấm hoàn lại không được cấp thêm 180.000 khi cùng quyền đang được R3 chiếm; giao X lặp không tăng lượng giao.

Timeout là chưa rõ kết quả, không tự chứng minh thất bại cuối cùng. Cần tra cứu/đối soát giao dịch nguồn và giữ ngăn chi trùng; chỉ xử lý lần thay thế khi điều kiện nghiệp vụ và kết quả cũ đã được làm rõ.

</details>

### Bài 4: tự dựng bảng và bản bàn giao

Đơn P4 có L1 là 3 áo, mỗi áo giá 250.000, giảm cấp đơn phân bổ cho L1 tổng 75.000; L2 là 1 mũ giá 200.000, giảm phân bổ 20.000. Phí giao 25.000 cho toàn đơn. Đã thu đủ. Không xét lại ưu đãi sau hủy và không hoàn phí khi hủy từng phần.

G1 giao thành công hai áo. Áo thứ ba được hủy hợp lệ trước bàn giao. Mũ nằm trong G2, đã bàn giao, lần giao đầu thất bại rồi giao lại thành công. Lệnh hoàn cho áo bị hủy thành công; sau đó nhận lại cả thông báo giao G1 và thông báo hoàn.

Yêu cầu:

- Tính tổng gốc, giá trị hủy và thu ròng cuối.
- Lập ít nhất sáu hàng chuyển, bao phủ chuẩn bị/bàn giao/giao/hủy/hoàn/lặp.
- Lập bảng Q0/C/H/P/D cuối theo từng dòng.
- Viết ba tiêu chí Given–When–Then cho hủy hợp lệ, giao lại và hoàn lặp.
- Nêu bản bàn giao cuối trong tối đa năm câu, không bỏ nghĩa vụ tiền.

<details>
<summary>Tự đối chiếu bài 4</summary>

L1 trước giảm là 750.000, sau giảm 675.000; mỗi áo thực trả 225.000. L2 sau giảm là 180.000. Tổng gốc: 675.000 + 180.000 + 25.000 = 880.000. Hủy một áo làm phát sinh quyền hoàn 225.000, thu ròng cuối 655.000. Phần hàng giữ lại là hai áo 450.000 cộng mũ 180.000 và phí 25.000, đúng 655.000.

Một bảng chuyển rút gọn có thể là:

| Nguồn | Sự kiện | Điều kiện chính | Đích và tác động |
| :--- | :--- | :--- | :--- |
| Đã chấp nhận, còn giữ | Chuẩn bị G1 | Đủ cửa tiền, không trùng phần | Đang chuẩn bị; lượng H chưa đổi |
| Đang chuẩn bị | Bàn giao G1 hai áo | Chưa hủy, phần có hiệu lực | L1 H giảm 2, P tăng 2 |
| G1 đã bàn giao | Giao G1 thành công | Bằng chứng đúng hai áo | L1 D tăng 2 |
| Áo thứ ba chưa bàn giao | Chấp thuận hủy | Quyền hợp lệ, hủy thắng | L1 C tăng 1, H giảm 1, quyền hoàn 225.000 |
| Mũ đang chuẩn bị | Bàn giao G2 | Chưa hủy, đủ cửa tiền | L2 H giảm 1, P tăng 1 |
| G2 đã bàn giao | Giao thử thất bại rồi giao lại | Cùng nhóm và phần lượng | Thất bại chưa tăng D; thành công tăng L2 D đúng 1 |
| Khoản hoàn đang xử lý | Xác nhận thành công | Đúng nguồn, đúng quyền 225.000 | Đã hoàn 225.000, còn phải hoàn 0 |
| Giao/hoàn đã thành công | Nhận lại cùng tác động | Định danh nguồn trùng | Không tăng D hoặc tiền hoàn |

| Dòng | Q0 | C | H | P | D |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | 3 | 1 | 0 | 2 | 2 |
| L2 | 1 | 0 | 0 | 1 | 1 |

Ba tiêu chí mẫu:

1. **Given** áo thứ ba chưa bàn giao và thuộc quyền giữ hiệu lực, **When** hủy được chấp thuận trước bàn giao, **Then** C của L1 tăng 1, H giảm 1, quyền hoàn bằng 225.000 và phí giữ nguyên 25.000.
2. **Given** G2 đã bàn giao một mũ, **When** lần thử đầu thất bại rồi giao lại thành công, **Then** P của L2 vẫn 1, D cuối bằng 1, không xuất thêm mũ và không tăng phí đã cam kết.
3. **Given** khoản hoàn 225.000 đã thành công, **When** cùng giao dịch được thông báo lại, **Then** tổng hoàn vẫn 225.000 và không hủy thêm áo.

Bản bàn giao mẫu: P4 đặt bốn đơn vị và thu 880.000. G1 giao hai áo; áo thứ ba hủy hợp lệ và được hoàn 225.000. G2 giao mũ thành công sau một lần thử thất bại, không xuất hoặc thu phí thêm. Cuối ca giao ba, hủy một, không còn phần phải giao và không còn khoản hoàn do hủy phải xử lý. Thu ròng 655.000 đối chiếu được với hàng không hủy và phí đã chốt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một hàng chuyển trạng thái cần cả kết quả không chấp thuận, thay vì chỉ ghi nguồn và đích khi thành công?
2. Vì sao không được dùng `Q0 = C + H + P + D` dù bốn số đều có ý nghĩa nghiệp vụ?
3. Khác biệt giữa “đã nhận yêu cầu hủy”, “đã chấp thuận hủy” và “đã hoàn tiền” nằm ở bằng chứng nào?
4. Khi cả yêu cầu hủy lẫn bàn giao đều đọc H = 1 từ màn hình, điều gì còn thiếu để quyết định hợp lệ?
5. Vì sao một mã thông báo mới không đủ chứng minh đã có thêm một lần thu, hoàn hoặc giao hàng?
6. Một đơn đã qua cửa kết thúc có được bỏ qua bằng chứng đính chính giao nhầm đến sau không? Phải bảo vệ những gì khi xử lý?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Người vận hành cần biết từ chối, trả xung đột hay chờ xác minh khi thiếu điều kiện; nếu bỏ cột này, mỗi màn hình có thể tự suy một kết quả khác. Hàng chuyển còn phải nói rõ tác động nào chưa được tạo, chẳng hạn chưa có quyết định hủy thì chưa tăng C và chưa phát sinh quyền hoàn.
2. D là phần đã giao thành công nằm trong P đã bàn giao, không phải tập độc lập. Cộng cả P và D sẽ đếm hai lần phần đã giao; có thể dùng Q0 = C + H + P hoặc tách P thành T + D trong đúng phạm vi ca không có mất hàng/trả về.
3. Đã nhận cần bản ghi yêu cầu và nội dung; chấp thuận cần quyết định có quyền, đúng phần lượng và qua cửa cạnh tranh; đã hoàn cần kết quả thành công của giao dịch tiền liên kết nghĩa vụ. Một bước không chứng minh bước sau đã xảy ra, nên phải lưu các định danh và trạng thái riêng.
4. Còn thiếu việc kiểm lại bản nền và thứ tự quyết định hiệu lực trên chính phần hàng tại lúc chốt. Hai bên không được cùng tiêu thụ một H; bên thua nhận kết quả xung đột/từ chối phù hợp. Nếu hàng thực tế vẫn rời kho sau hủy thắng, giữ quyết định và mở ngoại lệ vật lý, không sửa lén lịch sử thành bàn giao thắng.
5. Một tác động nguồn có thể được phát lại qua nhiều lần gửi và nhiều mã thông báo. Cần liên kết giao dịch, nhóm giao, phần lượng và tác động đã áp dụng; ngược lại, hai khoản thu thật khác nhau không được gộp chỉ vì cùng tiền. Nhờ đó chống lặp không che mất sự cố thật.
6. Không. Đính chính có xác thực có thể chứng minh căn cứ kết thúc trước đó sai, khác với một tin vận chuyển cũ vô hại. Phải giữ lịch sử, liên kết đúng bằng chứng và phạm vi, có người có thẩm quyền quyết định nghĩa vụ còn lại; không tự xuất thêm hoặc hoàn thêm chỉ vì nhận một trạng thái mới.

</details>

## Checklist nghiệm thu

- [ ] Mỗi hàng xác định đúng đối tượng, dòng/phần số lượng, trạng thái nguồn và bằng chứng sự kiện, không dùng nhãn toàn đơn thay cho mọi phần.
- [ ] Chính sách ca nêu cửa hủy, cửa bàn giao, cửa kết thúc, cách dùng ưu đãi và hoàn phí đủ để tính một kết quả duy nhất.
- [ ] Q0 giữ nguyên qua hủy; mọi mốc trong O-1911 thỏa Q0 = C + H + P và 0 ≤ D ≤ P trên từng dòng.
- [ ] Chuẩn bị/in nhãn chưa làm P tăng; giao lại cùng G2 không xuất thêm, không cộng P hoặc phí giao lần nữa.
- [ ] Hủy và bàn giao cạnh tranh chỉ có một quyết định hiệu lực trên cùng phần; kết quả khi dùng bản cũ được đặc tả rõ.
- [ ] CXL-01 tạo đúng một RO-01 là 135.000 theo phân bổ gốc; CXL-02 bị từ chối không tạo thêm hoàn 180.000.
- [ ] Bảng tiền tách quyền hoàn lịch sử, dư còn phải hoàn, tiền đang xử lý và hoàn thành công; timeout không tự giải phóng quyền để chi lại.
- [ ] Gửi lại cùng mã/cùng nội dung trả kết quả cũ; cùng mã/khác nội dung trả xung đột mà không thay quyết định gốc.
- [ ] Thông báo mới cho cùng tác động nguồn không tăng thu, hoàn hoặc lượng giao; giao dư/thu dư thật vẫn có đường mở ngoại lệ.
- [ ] E14 là tin cũ không làm lùi D, còn đính chính xác thực được xử lý có bằng chứng và không xóa lịch sử.
- [ ] Cuối ca đối chiếu giao 4, hủy 1, còn giao 0; thu 840.000, hoàn 135.000, thu ròng 705.000 và không còn nghĩa vụ hoàn do hủy.
- [ ] Ca tồn cuối giữ tổng hiệu lực không vượt 1; tiền tới muộn của người thua không tước giữ của người thắng hoặc tạo hoàn trùng.

## 12. Tự rà soát sản phẩm trước khi bàn giao

Một bảng chuyển trạng thái chỉ sẵn sàng dùng khi người đọc có thể kiểm tra cùng lúc ba lớp:

- **Quyền quyết định:** ai được yêu cầu, điều kiện tại thời điểm chốt, bên thắng khi cạnh tranh và kết quả khi điều kiện không đạt.
- **Bảo toàn lượng–tiền:** một phần số lượng không đồng thời hủy và bàn giao; giao lại không xuất thêm; hoàn dựa trên tiền thực trả và không vượt quyền nguồn.
- **Khả năng giải thích:** truy được trạng thái hiện tại về bản chụp giá, yêu cầu, quyết định, nhóm giao, khoản thu và khoản hoàn mà không sửa mất lịch sử.

Hãy thử hỏi trên chính O-1911: “Vì sao giao bốn thay vì năm?”, “Vì sao hoàn 135.000 chứ không phải 150.000?”, “Vì sao lần hủy thứ hai không làm tăng tiền hoàn?”, “Vì sao giao thất bại không tạo hàng mới?”. Nếu mỗi câu có một đường bằng chứng rõ ràng và một tiêu chí kiểm chứng tương ứng, bảng đã làm đúng vai trò phân tích nghiệp vụ thay vì chỉ sắp xếp tên trạng thái.

## Tài liệu tham khảo

1. [Shopify Admin GraphQL — FulfillmentOrder](https://shopify.dev/docs/api/admin-graphql/latest/objects/FulfillmentOrder): Tra cách tách công việc dự kiến thực hiện theo nhóm hàng và vòng đời xử lý; đối chiếu với phần số lượng, không coi một nhãn thực hiện là bằng chứng mọi nghĩa vụ của đơn đã xong.
2. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, giới hạn theo khoản thu nguồn và các kết quả hoàn để phân biệt nghĩa vụ với giao dịch. Giá trị 135.000 và cửa hủy của O-1911 vẫn là chính sách giả định của ca.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra vai trò định danh yêu cầu và kiểm tra nội dung khi gửi lại; đối chiếu với kiểm soát một tác động nghiệp vụ, không dùng thời hạn khóa của nhà cung cấp thay cho lịch sử đơn và quyền hoàn.
