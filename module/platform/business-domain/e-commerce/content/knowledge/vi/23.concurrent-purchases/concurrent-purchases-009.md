# Thực hành lập chuỗi sự kiện chứng minh không bán vượt số tồn được phép

> **Trọng tâm bài học:** Dựng nhật ký quyết định và sổ theo từng nguồn để kiểm chứng lượng giữ cộng lượng đã xuất ở mọi tiền tố, kể cả khi yêu cầu gửi lại hoặc tiền đến muộn. **Nguyên tắc cốt lõi:** Chỉ bằng chứng có thẩm quyền mới làm đổi hàng, tiền và quyền lợi; số dư cuối đúng không xóa được một lần cam kết vượt nguồn trước đó.

## Mục tiêu học tập

- Xác định đúng mã hàng, nguồn, phần chất lượng và mức dự phòng dùng làm phạm vi chứng minh.
- Lập chuỗi quyết định trước/sau, tính C, H, X và A để tìm tiền tố vi phạm đầu tiên.
- Đối chiếu giữ–nhả–xuất theo quyền với vật lý–nhận trả–chất lượng mà không tạo thêm nguồn ảo.
- Phân loại bản gửi lại, tác vụ cũ, quyết định mới và kết quả chưa rõ theo danh tính cùng tiền đề.
- Bàn giao bộ bằng chứng và tiêu chí nghiệm thu nối được lượng hàng, ưu đãi và từng khoản thu/hoàn.

## 1. Đích thực hành: chứng minh từng bước, không chỉ nhìn số dư cuối

Hai khách cùng thấy “còn hàng”, hai yêu cầu đều được gửi đi và một phản hồi bị mất. Sau đó một khách hủy bớt, người khác mua phần vừa được nhả, kho xuất hàng rồi nhận một món trả về. Cuối ngày tồn khả dụng vẫn không âm. Kết quả đó **chưa chứng minh** hệ thống không từng hứa cùng một sản phẩm cho hai người.

Bài này yêu cầu lập chuỗi sự kiện có bằng chứng để trả lời:

- Ở mỗi điểm quyết định, còn bao nhiêu quyền nhận đơn mới trên đúng nguồn?
- Ai đã có quyền giữ hợp lệ, ai chỉ mới được tiếp nhận yêu cầu?
- Chuyển giữ tạm sang giữ theo đơn có bị tính trừ lần thứ hai không?
- Hủy, hết hạn, xuất và nhận trả tác động đúng phần số lượng hay chưa?
- Yêu cầu gửi lại, thông báo cũ và khoản thu muộn có tạo thêm quyền hàng không?

Sản phẩm bàn giao là đề thực hành, nhật ký có thứ tự quyết định, sổ lượng theo nguồn, bằng chứng bảo toàn và các tiêu chí nghiệm thu. Không cần chọn công nghệ khóa cụ thể; cần mô tả được kết quả mà cơ chế thực thi phải bảo đảm và cách kiểm chứng nó.

Phạm vi là nghiệp vụ thương mại điện tử. Giỏ và từng dòng đơn quyết định lượng giữ, giá chốt, phân bổ ưu đãi và tiền hoàn. Không dùng trạng thái thanh toán thay quyền hàng; không dùng số tồn chung ở đầu sản phẩm để che sai lệch giữa kho, chất lượng hoặc phần lượng.

## 2. Đề thực hành và chính sách được chốt

Các mã và số liệu sau là dữ liệu giả định. Lượng là đơn vị nguyên, tiền là đồng Việt Nam; không có thuế cộng thêm ngoài giá nêu trong đề.

### 2.1. Nguồn hàng đầu kỳ

Chỉ lấy hàng từ kho K1; không nhận đặt trước và không được bán âm. BT-500 là bình nước; TU-100 là túi vải. Phần không được bán và dự phòng **không chồng lấn**.

| Mã tại K1 | Vật lý trong kho | Không được bán | Dự phòng | Giữ hiệu lực | Khả dụng nhận mới |
| :--- | ---: | ---: | ---: | ---: | ---: |
| BT-500 | 4 | 1 | 1 | 0 | 2 |
| TU-100 | 6 | 1 | 1 | 0 | 4 |

Không được bán gồm hàng bị chặn chất lượng. Dự phòng là hàng đạt nhưng không dành để nhận đơn mới. Trong ca chính, các mức này không đổi, trừ một bình nhận trả được bổ sung vào nhóm chờ kiểm tra rồi rời nhóm đó khi kiểm tra đạt.

```text
Bình: 4 - 1 - 1 - 0 = 2 có thể nhận mới.
Túi: 6 - 1 - 1 - 0 = 4 có thể nhận mới.
```

### 2.2. Lần xác nhận mua và giá

An xác nhận PI-A/v7: hai bình giá 200.000/chiếc và một túi giá 100.000. Tiền hàng gốc 500.000 đủ điều kiện giảm 50.000. Phí giao toàn đơn 20.000. Giảm cấp đơn phân bổ theo tỷ trọng giá gốc, chốt lúc chấp nhận; hai bình chia đều giảm của dòng.

Chính sách ca: sau chấp nhận, hủy/trả một phần **không xét lại điều kiện ưu đãi**; phí giao không hoàn trong hai trường hợp hủy một bình và trả bình còn lại.

| Dòng của An | Lượng | Giá gốc thành tiền | Giảm phân bổ | Hàng thực trả |
| :--- | ---: | ---: | ---: | ---: |
| L-A-BT | 2 | 400.000 | 40.000 | 360.000 |
| L-A-TU | 1 | 100.000 | 10.000 | 90.000 |
| Tổng hàng | 3 | 500.000 | 50.000 | 450.000 |
| Phí giao | Không áp dụng | 20.000 | 0 | 20.000 |
| Tổng phải trả | Không áp dụng | 520.000 | 50.000 | **470.000** |

Mỗi bình của An thực trả 180.000; đó là căn cứ hoàn, không phải giá danh mục 200.000.

Bình xác nhận PI-B mua một bình, không ưu đãi, tiền hàng 200.000 cộng phí 20.000, tổng 220.000. Chi về sau tạo PI-C mới mua một bình, cũng tổng 220.000. PI-C là ý định mua mới, không phải bản gửi lại của Bình.

### 2.3. Chính sách quyền hàng

1. Xem sản phẩm hoặc đọc giỏ không cấp quyền.
2. Tiếp nhận yêu cầu chỉ có danh tính lần mua, chưa chứng minh giữ thành công.
3. Cấp giữ phải kiểm tra và chốt trên nguồn có thẩm quyền, không cho các quyết định cạnh tranh cùng dùng phần còn lại.
4. Chỉ nhận đơn khi đủ quyền hiệu lực cho bản xác nhận và các điều kiện bắt buộc khác.
5. Giữ tạm chuyển thành quyền theo đơn bằng kế thừa; không trừ nguồn lần hai cho cùng phần nhu cầu.
6. Xuất tiêu thụ quyền và giảm vật lý. Hủy phần chưa xuất chỉ nhả giữ, không tăng vật lý.
7. Nhận trả và kiểm tra đạt tách biệt. Hàng chờ kiểm tra không nhận đơn mới.
8. Cùng lần mua/cùng nội dung gửi lại phải liên kết kết quả cũ; không thêm đơn, giữ hoặc lượt ưu đãi. Cùng mã đổi nội dung là xung đột.
9. Thu tiền của lần mua không được nhận không hồi sinh quyền đã mất hoặc lấy quyền khách khác.

Ca này cho phép nhận đơn khi có quyền hàng và các điều kiện chấp nhận đã đạt, sau đó thu tiền theo cùng lần mua; khi giao phải có căn cứ tiền phù hợp. Không suy “chưa nhận bản tin thu” thành “chưa có đơn”.

### 2.4. Diễn tiến cần giải

- An và Bình cùng đọc thấy hai bình khả dụng; An xin hai, Bình xin một.
- Quyết định cấp cho An thắng: giữ hai bình và một túi, rồi nhận thành O-A.
- Bình không giữ được bình, không được chấp nhận. PAY-B 220.000 lại thu thành công đến muộn, cần hoàn đủ.
- Phản hồi nhận O-A bị mất. An gửi lại PI-A/v7; thông báo PAY-A 470.000 cũng đến lặp.
- An được hủy một bình trước xuất: nhả một quyền và được hoàn 180.000.
- Sau khi hủy hiệu lực, Chi tạo PI-C, giữ một bình vừa rảnh và nhận thành O-C.
- Tác vụ hết hạn của quyền tạm cũ của An đến sau chuyển quyền theo đơn.
- Kho xuất bình của An, túi của An, bình của Chi bằng ba chứng từ đúng phạm vi.
- An trả bình đã nhận. Kho nhận một bình chờ kiểm tra, sau đó cho bán lại vì đạt. Phát sinh quyền hoàn 180.000 riêng với hoàn do hủy.
- Bản tin nhận, kiểm tra và hoàn có thể đến lặp.

### 2.5. Đầu ra cần nộp

Lập bảng trước/sau cho từng tác động; chỉ rõ hàng không đổi lượng. Chứng minh không có tiền tố nào dùng quá nguồn. Đối chiếu giữ–nhả–xuất theo quyền, vật lý theo chứng từ, ưu đãi và tiền. Viết ca kiểm thử cho cạnh tranh, phát lại, hết hạn cũ, tiền muộn và chất lượng.

Tự làm trước các phần 3–7, rồi so với lời giải. Nếu kết quả khác, tìm mốc đầu khác biệt thay vì sửa số cuối cho giống đáp án.

## 3. Hạt dữ liệu và hai lớp bất biến

### 3.1. Bắt đầu từ nguồn

Nguồn tranh chấp là BT-500/K1/phần đủ điều kiện bán. Hàng ở kho khác, bình lỗi hoặc dự phòng không được đưa vào để cân bảng. Túi có sổ riêng; không cộng bình và túi thành “sáu món” rồi cấp ba bình.

Nếu có kho ảo hoặc nhiều kênh cùng lấy K1, phải ánh xạ về cùng bể nguồn. Hai tên hiển thị không tạo hai nguồn vật lý độc lập. Bài giới hạn một kho để tập trung vào thứ tự và phạm vi tác động.

### 3.2. Ảnh chụp hiện tại

```text
A = P - N - B - H
```

- P: vật lý trong kho của đúng mã và phạm vi.
- N: vật lý không được bán, gồm nhận trả chờ kiểm tra.
- B: dự phòng không chồng N.
- H: tổng giữ hiệu lực chưa xuất; mỗi phần nhu cầu tính một lần.
- A: khả dụng nhận mới.

Công thức này chỉ đúng với định nghĩa trên. Nếu nguồn đã cung cấp một số tồn ròng trừ giữ, không được lấy số đó làm P rồi trừ H lần nữa.

### 3.3. Sổ nguồn lũy kế

```text
C = C0 + R_ok - D
A = C - X - H
H >= 0; X >= 0; A >= 0
X + H <= C
```

C0 là nguồn được phép bán đầu kỳ, bằng 2 bình. R_ok là lượng thực tế đã xác nhận đủ điều kiện trở lại nguồn bán trong kỳ; không gồm mới đề nghị trả. D là giảm nguồn đủ điều kiện đã xác minh; ca chính bằng 0. X là tổng xuất hợp lệ trong kỳ, không giảm lịch sử khi nhận trả.

Nhận trả đạt một bình làm R_ok tăng 1; không vừa tăng R_ok vừa giảm X của lần giao cũ. Trộn hai cách sẽ tạo thêm một bình ảo.

### 3.4. Phải đúng ở mọi tiền tố

Tiền tố là phần chuỗi từ đầu đến một quyết định bất kỳ. Kiểm C − X − H tại mỗi tiền tố. Nếu có một mốc âm, chuỗi đã dùng vượt nguồn trong mô hình chốt, dù một hủy sau đó đưa số cuối trở về không âm.

| Chuỗi lỗi độc lập | C | H | X | C − X − H |
| :--- | ---: | ---: | ---: | ---: |
| Đầu kỳ | 2 | 0 | 0 | 2 |
| Cấp An 2 | 2 | 2 | 0 | 0 |
| Vẫn cấp Bình 1 | 2 | 3 | 0 | **−1** |
| Sau đó nhả 1 | 2 | 2 | 0 | 0 |

Hàng cuối không xóa vi phạm trước. Không dùng phép ép số âm về 0 để báo PASS.

### 3.5. Luồng kiểm chứng một tác động

Sơ đồ sau là quy trình nghiệm thu, không quy định phải triển khai bằng một công nghệ khóa cụ thể. Mọi nhánh thay đổi lượng phải quay lại kiểm cả sổ quyền và sổ nguồn; nhánh chưa rõ không được tự chọn kết quả thuận lợi để tiếp tục bán.

```mermaid
flowchart TD
    A["Chốt nguồn và số dư đầu kỳ"] --> B["Nhận bằng chứng của mốc tiếp theo"]
    B --> C{"Đủ danh tính và tiền đề?"}
    C -- "Không" --> D["Ghi chưa đủ bằng chứng và đối chiếu"]
    C -- "Có" --> E{"Tác động đã áp dụng?"}
    E -- "Có" --> F["Liên kết lần nhận lại và giữ nguyên lượng"]
    E -- "Chưa" --> G{"Loại tác động nghiệp vụ?"}
    G -- "Cấp giữ" --> H["Chỉ cấp phần không vượt khả dụng tại điểm chốt"]
    G -- "Nhả hoặc xuất" --> I["Kiểm đúng phần quyền còn hiệu lực chưa dùng"]
    G -- "Nhận trả hoặc chất lượng" --> J["Tách vật lý khỏi quyền đưa lại vào nguồn bán"]
    G -- "Tiền hoặc chuyển quyền" --> K["Không tự mở thêm nguồn hàng"]
    H --> L["Ghi quyết định và số dư trước sau"]
    I --> L
    J --> L
    K --> L
    F --> M{"Hai lớp bất biến và liên kết đều đúng?"}
    L --> M
    M -- "Không" --> N["Báo mốc vi phạm đầu và tác động gây sai"]
    M -- "Có" --> O{"Còn mốc trong chuỗi?"}
    O -- "Có" --> B
    O -- "Không" --> P["Bàn giao kết luận theo phạm vi cùng nghĩa vụ còn mở"]
```

## 4. Nhật ký phải phản ánh quyết định, không chỉ thời gian nhận tin

### 4.1. Dữ liệu tối thiểu

| Thông tin | Câu hỏi được giải |
| :--- | :--- |
| Lần xác nhận và phiên bản | Cùng ý định/cùng nội dung hay mua mới? |
| Mã thao tác, quyền, tác động | Thử lại hay biến động mới? |
| Nguồn, dòng, phần lượng | Quyết định dùng bao nhiêu ở đâu? |
| Phiên quyền trước/sau | Có dùng bản nền cũ không? |
| Thứ tự quyết định tại nguồn | Quyền cạnh tranh nào hiệu lực trước? |
| Thời điểm nguồn và tiếp nhận | Có tin muộn hoặc thiếu tiền đề không? |
| Kết quả và chứng từ | Cấp, nhả, xuất, từ chối hay chưa rõ? |
| Chủ thể có thẩm quyền | Ai xác nhận được sự thật này? |

Đồng hồ trình duyệt và thứ tự tin đến màn hình không thay thứ tự chốt tại nguồn. Nếu không có thứ tự toàn hệ thống, dùng thứ tự theo nguồn và quan hệ tiền đề giữa chúng. Không tự xếp các mốc chưa rõ rồi kết luận đã chứng minh.

Ví dụ, muốn chứng minh Chi dùng phần An đã nhả, cần quyết định nhả hiệu lực trước quyết định cấp cho Chi trên cùng nguồn. Hai thời điểm hiển thị khác nhau một giây không đủ nếu chúng do hai đồng hồ lệch nhau ghi nhận.

### 4.2. Sự kiện khác bản tin về sự kiện

Một quyết định cấp có thể phát ba bản tin vì gửi lại. Nhật ký tiếp nhận có ba bản tin nhưng sổ quyền chỉ có một tác động. Ngược lại, hai xuất thật khác chứng từ không được gộp chỉ vì cùng lượng và gần thời gian.

Kiểm cả hai lớp:

- Lớp truyền: nhận bản tin nào, xác minh nguồn ra sao.
- Lớp nghiệp vụ: tác động nào đã áp dụng cho quyền/chứng từ nào.

Một mã bản tin mới cho chứng từ cũ không cộng thêm lượng. Một nghiệp vụ mới hợp lệ không bị bỏ chỉ vì giống nội dung trước.

### 4.3. Giữ tạm chuyển sang đơn

H-A-BT ban đầu thuộc PI-A/v7; khi nhận O-A, quyền được kế thừa và đổi phiên/phạm vi phù hợp. H vẫn 2. Nếu nền tảng có hai đối tượng tên khác nhau, phải chứng minh sự thay thế không để hai ràng buộc độc lập cùng tồn tại cho một phần nhu cầu.

Phân bổ kho phục vụ lấy hàng có thể nằm trong quyền. Khi chọn mô hình đó, không trừ thêm H lúc tạo phiếu lấy rồi lại trừ lúc nhận đơn. Báo cáo phải phân biệt chi tiết thực hiện với nghĩa vụ nguồn.

## 5. Ví dụ hoàn chỉnh: chứng minh chuỗi An–Bình–Chi không bán vượt nguồn

**Đầu vào của sản phẩm mẫu:** BT-500/K1 có hai bình được phép nhận mới, TU-100/K1 có bốn túi; không bán âm và không nhận đặt trước. An xác nhận hai bình cùng một túi, chốt 470.000 đồng sau phân bổ giảm; Bình xin một bình nhưng thua, còn Chi chỉ xin mua mới sau khi một phần quyền của An đã được nhả. Các số vật lý, chất lượng và chính sách tiền ở mục 2 là căn cứ bất biến của ca, không dùng giá hiện tại để dựng lại quyền hoàn.

**Đầu ra cần bàn giao:** bảng E00–E19 dưới đây, sổ từng quyền và vật lý ở mục 6, sổ thu/hoàn ở mục 7 cùng mẫu bằng chứng ở mục 9. Kết quả phải giải thích được bình khả dụng cuối 1, túi khả dụng cuối 3 và thu ròng 330.000 đồng, đồng thời chỉ ra vì sao không có mốc trung gian vượt nguồn.

Các mốc E là thứ tự diễn giải theo quyết định có hiệu lực, không phải quy định về số mili giây. Mỗi hàng là trạng thái sau mốc. Không có bổ sung nguồn nào ngoài bình trả đạt.

| Mốc | Bằng chứng/quyết định | C | H | X | A | Kết luận |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| E00 | Đối chiếu nguồn đầu | 2 | 0 | 0 | 2 | Chỉ hai bình được nhận |
| E01 | An và Bình đọc tồn | 2 | 0 | 0 | 2 | Chưa ai có quyền |
| E02 | Cấp H-A-BT: 2 cho PI-A/v7 | 2 | 2 | 0 | 0 | An dùng hết khả dụng |
| E03 | Từ chối giữ PI-B | 2 | 2 | 0 | 0 | Không có H-B hiệu lực |
| E04 | Nhận O-A, kế thừa H-A-BT | 2 | 2 | 0 | 0 | Không giữ lần hai |
| E05 | Gửi lại PI-A/v7, trả O-A | 2 | 2 | 0 | 0 | Không thêm đơn/quyền |
| E06 | Thu PAY-A và nhận tin thu lặp | 2 | 2 | 0 | 0 | Tiền không cấp thêm bình |
| E07 | Thu muộn PAY-B, mở hoàn | 2 | 2 | 0 | 0 | Không lấy quyền An |
| E08 | Hủy hợp lệ 1 bình của O-A | 2 | 1 | 0 | 1 | Nhả phần chưa xuất |
| E09 | PI-C được cấp H-C-BT: 1 | 2 | 2 | 0 | 0 | Dùng phần nhả sau E08 |
| E10 | Nhận O-C, thu PAY-C | 2 | 2 | 0 | 0 | Kế thừa quyền của Chi |
| E11 | Hết hạn phiên tạm cũ của An | 2 | 2 | 0 | 0 | Không nhả quyền theo đơn |
| E12 | X-A-BT xuất bình của An | 2 | 1 | 1 | 0 | H giảm, X tăng 1 |
| E13 | Xuất túi của An | 2 | 1 | 1 | 0 | Không đổi sổ bình |
| E14 | X-C-BT xuất bình của Chi | 2 | 0 | 2 | 0 | Không còn giữ chưa xuất |
| E15 | Chấp thuận An trả bình | 2 | 0 | 2 | 0 | Chưa nhập vật lý |
| E16 | Nhận bình trả, chờ kiểm tra | 2 | 0 | 2 | 0 | Chưa tăng nguồn bán |
| E17 | Kiểm tra đạt, cho bán lại 1 | 3 | 0 | 2 | 1 | R_ok tăng, X giữ lịch sử |
| E18 | Bản tin nhận/kiểm tra lặp | 3 | 0 | 2 | 1 | Không thêm R_ok |
| E19 | Xác nhận các khoản hoàn | 3 | 0 | 2 | 1 | Tiền đổi, quyền không đổi |

Mọi hàng thỏa H + X ≤ C. Từ E02 đến E07, từ E09 đến E16 không có dư địa nhận thêm bình. Yêu cầu cấp mới trong các khoảng đó phải từ chối hoặc chuyển nhánh chờ được công bố, không cam kết đã có hàng.

### 5.1. Chứng minh bằng các chuyển hợp lệ

1. **Cấp q:** q dương, không vượt A tại điểm chốt; H tăng q, A giảm q.
2. **Nhả q:** q thuộc phần quyền hiệu lực chưa xuất; H giảm q, A tăng q. C và P không tăng.
3. **Xuất q:** q không vượt phần giữ có thể tiêu thụ; H giảm q, X tăng q. A không đổi nếu không có tác động khác.
4. **Cho bán lại q:** có chứng từ nhận và kết luận đủ điều kiện; C tăng q, A tăng q; X không giảm.
5. **Chuyển quyền, đọc, phát lại:** không đổi lượng nếu không có quyết định mới.

Mỗi chuyển giữ bất biến nếu đầu vào đúng. Điều kiện kiểm tra và chốt tại nguồn là cốt lõi: đọc A trước rồi hai tiến trình cùng ghi theo bản cũ không đủ cho lập luận này.

### 5.2. Không chọn người thắng bằng câu chuyện cuối

Bình bị thu không làm E03 trở thành cấp quyền thành công. Chi được mua không có nghĩa Chi thắng cuộc tranh đầu; Chi dùng nguồn giải phóng ở E08 trong quyết định sau. Giữ cả hai sự thật mới giải thích được với khách và đối chiếu tiền đúng.

Bằng chứng không bán vượt cũng không đồng nghĩa ưu tiên luôn công bằng. Nếu cửa hàng hứa ưu tiên theo thứ tự hợp lệ, cần kiểm riêng chính sách đó; không suy từ việc số lượng an toàn.

### 5.3. Vì sao chọn cách chứng minh này?

1. **Tách sổ theo mã và bể nguồn:** phần túi còn dư không thể bù một bình thiếu, còn hai kênh cùng lấy K1 vẫn tranh cùng nguồn. Nhờ vậy kết luận không bị che bởi tổng toàn giỏ hoặc tên kho hiển thị.
2. **Kiểm mọi tiền tố theo quyết định có hiệu lực:** E08 phải chốt nhả trước E09 mới cấp được cho Chi. Nếu chỉ so đầu/cuối hoặc xếp theo lúc tin tới màn hình, một khoảng cấp chồng có thể biến mất khỏi kết luận.
3. **Kế thừa quyền và giữ xuất lũy kế:** E04 không tạo giữ mới; E17 bổ sung R_ok thay vì xóa X. Hai quy tắc giải thích đúng việc đổi hình thức quyền và hàng trả mà không nhân nguồn lên hai lần.
4. **Nối tiền về đúng cam kết, không dùng tiền phân xử hàng:** mỗi bình của An hoàn theo 180.000 đã chốt; Bình hoàn khoản thu muộn 220.000 vì không có đơn được nhận. Tách căn cứ ngăn việc tiền của người thua tước quyền người thắng hoặc áp phân bổ của đơn khác.

**Nhánh ngoại lệ của chính ca:** nếu bình An trả ở E16 bị kết luận hỏng thay vì đạt, E17 không tăng R_ok. Khi đó bình có P = 3, N = 2, B = 1, H = 0 nên A = 0; C = 2, X = 2 vẫn giải thích đúng nguồn. Nghĩa vụ hoàn đã duyệt tiếp tục được đối chiếu theo căn cứ riêng, không tạo một bình bán được chỉ để khớp số tiền hoàn. Mục 8.3 giữ nhánh này độc lập với kết quả đạt của ca chính.

## 6. Đối chiếu túi, vật lý và vòng đời quyền

### 6.1. Túi có sổ độc lập

| Mốc TU-100 | P | N | B | H | A |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Đầu kỳ | 6 | 1 | 1 | 0 | 4 |
| Giữ túi cho An | 6 | 1 | 1 | 1 | 3 |
| Nhận O-A và gửi lại | 6 | 1 | 1 | 1 | 3 |
| Hủy một bình | 6 | 1 | 1 | 1 | 3 |
| Xuất túi E13 | 5 | 1 | 1 | 0 | 3 |
| Cuối ca | 5 | 1 | 1 | 0 | **3** |

Hủy bình không nhả túi. Trả bình không tăng túi. Hai lần giao An có thể là hai kiện nhưng vẫn trỏ đúng dòng, quyền, lượng của O-A.

### 6.2. Vật lý và chất lượng bình

| Mốc BT-500 | P | N | B | H | A |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Đầu kỳ | 4 | 1 | 1 | 0 | 2 |
| Giữ và nhận O-A | 4 | 1 | 1 | 2 | 0 |
| Hủy một bình | 4 | 1 | 1 | 1 | 1 |
| Chi giữ bình | 4 | 1 | 1 | 2 | 0 |
| Xuất cho An | 3 | 1 | 1 | 1 | 0 |
| Xuất cho Chi | 2 | 1 | 1 | 0 | 0 |
| Nhận trả chờ kiểm tra | 3 | 2 | 1 | 0 | 0 |
| Kiểm tra đạt | 3 | 1 | 1 | 0 | **1** |

Lúc nhận, P và N cùng tăng 1. Khi cho bán, P không tăng lần nữa; N giảm 1. Chỉ một lần tăng khả dụng cho bình nhận trả đạt.

### 6.3. Sổ quyền không bị viết lại khi trả

G là tổng cấp vào quyền, U là tổng nhả, X là tiêu thụ xuất. Không chuyển nguồn trong ca này nên từng quyền thỏa G = H + U + X.

| Quyền | G | H cuối | U | X | Đối chiếu |
| :--- | ---: | ---: | ---: | ---: | :--- |
| H-A-BT | 2 | 0 | 1 | 1 | 2 = 0 + 1 + 1 |
| H-A-TU | 1 | 0 | 0 | 1 | 1 = 0 + 0 + 1 |
| H-C-BT | 1 | 0 | 0 | 1 | 1 = 0 + 0 + 1 |

Tổng cấp bình lũy kế là 3 dù đầu kỳ chỉ 2. Không tự kết luận bán vượt: An nhả một trước khi Chi được cấp. Cần so quyền đang hiệu lực cộng đã xuất với nguồn tại từng mốc, không coi mọi lần cấp lịch sử cùng tồn tại.

Bình trả không biến X-A-BT thành chưa xuất và không phục hồi H-A-BT. Đó là biến động nhận/chất lượng mới liên kết lần giao cũ.

## 7. Đối chiếu tiền và ưu đãi

### 7.1. Mỗi hoàn có căn cứ riêng

| Khách/căn cứ | Thu thành công | Quyền hoàn | Hoàn thành công cuối | Thu ròng |
| :--- | ---: | ---: | ---: | ---: |
| An: hủy 1 và trả 1 bình | 470.000 | 180.000 + 180.000 | 360.000 | 110.000 |
| Bình: không nhận đơn, thu muộn | 220.000 | 220.000 | 220.000 | 0 |
| Chi: mua một bình | 220.000 | 0 | 0 | 220.000 |
| Tổng kiểm tra | **910.000** | **580.000** | **580.000** | **330.000** |

An giữ túi 90.000 và phí 20.000, ròng 110.000. Chi giữ bình 200.000 cộng phí 20.000, ròng 220.000. Tổng ròng 330.000 = 110.000 + 220.000.

Bình và Chi không được dùng giá trị phân bổ 180.000 của O-A; họ có cam kết riêng. An cũng không bị tính lại túi thành 100.000 sau hủy/trả vì chính sách đã chốt không xét lại.

### 7.2. Tiền chưa rõ không phải quyền thử lại độc lập

Khi hoàn còn chờ, “đã hoàn thành công” phản ánh thực tế, nhưng nghĩa vụ và hạn mức đang xử lý vẫn được bảo vệ. Không lập một hoàn mới chỉ vì bản tin chậm. Phải phân biệt nghĩa vụ, lần thử, giao dịch và kết quả cuối.

Hoàn An có thể duyệt trước hoặc sau kiểm tra theo chính sách, nhưng bán lại chỉ khi nhận/chất lượng đủ bằng chứng. Một hoàn thành công không là chứng từ nhập kho. Nếu trả không đạt, không tự xóa quyền hoàn đã được phê duyệt chỉ để làm hai sổ bằng nhau.

### 7.3. Ưu đãi cần sổ riêng

An có một lần dùng ưu đãi; gửi lại không thêm lượt. Hồ sơ giữ tham chiếu lần xác nhận và phân bổ 50.000. Trong bài, hủy/trả không phục hồi lượt dùng ưu đãi đã áp dụng O-A.

Kiểm một đơn là chưa đủ: có thể một đơn nhưng giữ hai lần, trừ hai lượt mã hoặc khởi tạo hai khoản thu. Nghiệm thu phải đối chiếu riêng đơn, quyền hàng, quyền ưu đãi và tiền.

## 8. Các chuỗi cạnh tranh thử độc lập

Không cộng các ca sau vào lời giải chính.

### 8.1. Hủy cạnh tranh với xuất cùng một đơn vị

Một quyền còn 1 chưa xuất. Chỉ hai kết quả hợp lệ:

| Kết quả | Tác động | Tiếp theo |
| :--- | :--- | :--- |
| Hủy thắng | H giảm 1, U tăng 1; X không tăng | Chặn xuất từ quyền cũ; xử lý tiền theo căn cứ |
| Xuất thắng | H giảm 1, X tăng 1; U không tăng | Hủy trước xuất không còn áp dụng; dùng luồng phù hợp |

Không cho U và X cùng tăng 1 khi G chỉ 1. Nếu kho thực sự giao sau quyết định hủy, mở ngoại lệ và đối chiếu; không sửa lịch sử cho cả hai trông hợp lệ.

### 8.2. Hết hạn và nhận đơn

Nhận đơn thắng với quyền hợp lệ thì hết hạn phiên cũ không nhả quyền mới. Hết hạn thắng và nguồn thuộc khách khác thì tiền muộn không hồi sinh quyền cũ.

Có thể đề nghị phục hồi bằng quyền mới sau kiểm tra nguồn, nhưng đó là quyết định mới. Nếu kết quả nhả chưa rõ, đối chiếu nguồn; không vừa coi đã nhả để bán tiếp vừa coi còn giữ để nhận đơn đầu.

### 8.3. Nhận trả không đạt

Đổi E17 thành không đạt: P cuối 3, N bằng 2, B bằng 1, H bằng 0, A bằng 0. C vẫn 2, X vẫn 2, không có R_ok mới. Quyền hoàn theo căn cứ riêng, không tăng tồn bán để khớp số đã hoàn.

### 8.4. Phát hiện thiếu nguồn sau cam kết

Nếu kiểm kê xác minh nguồn giảm từ 2 xuống 1 khi H là 2, bất biến không còn đúng sau điều chỉnh. Ghi thiếu bảo đảm và xử lý đơn ảnh hưởng: tìm nguồn thay đủ điều kiện, thỏa thuận đổi cam kết hoặc hủy/hoàn.

Không tăng C giả, không ép A về 0 để báo an toàn, không xóa quyền khách. Lời chứng minh phụ thuộc nguồn đúng/đủ; nó không bảo đảm hàng không hỏng hay mất sau lúc nhận đơn.

## 9. Mẫu bàn giao và phát hiện bằng chứng thiếu

```text
Lần xác nhận: PI-A/v7; đơn: O-A; tổng gốc: 470.000
L-A-BT: đặt 2, hủy trước xuất 1, xuất 1, nhận trả 1
L-A-TU: đặt 1, xuất 1, không trả
H-A-BT: cấp 2, nhả 1, xuất 1, còn hiệu lực 0
H-A-TU: cấp 1, nhả 0, xuất 1, còn hiệu lực 0
Nguồn: K1; đối chiếu riêng mã và chất lượng
Hoàn do hủy: 180.000, liên kết phần hủy L-A-BT
Hoàn do trả: 180.000, liên kết dòng trả và X-A-BT
PAY-A: thu 470.000; hoàn cuối 360.000; thu ròng 110.000
Gửi lại PI-A/v7: không thêm đơn, quyền hoặc lượt ưu đãi
```

Với mỗi số tổng, hỏi ngược:

- H về 0 do xuất/nhả hết hay bị xóa không căn cứ?
- X bằng 2 do hai chứng từ hay nhập lặp một chứng từ?
- R_ok bằng 1 đã có nhận và cho bán chưa?
- Chi được cấp sau phần nhả hiệu lực hay chỉ suy từ hai đồng hồ?
- Hoàn An có truy về mỗi bình thực trả 180.000 không?
- Phát lại kết quả nhận ban đầu có hiển thị trạng thái hiện tại riêng, tránh làm khách tưởng phần đã hủy vẫn sẽ giao không?

Thiếu bằng chứng nào thì ghi rõ kết luận chưa xác minh được. “Hệ thống đã xử lý đúng” không phải bằng chứng.

## 10. Bộ tiêu chí nghiệm thu

| Mã | Cho trước | Khi | Phải kiểm chứng |
| :--- | :--- | :--- | :--- |
| AC01 | Nguồn bình có A = 2 | An xin 2, Bình xin 1 | Tổng giữ không vượt 2; ca chính chỉ An được cấp |
| AC02 | Cùng ảnh chụp ban đầu | Hai yêu cầu chốt | Kiểm nguồn hiện hành, không dùng riêng bản đọc cũ |
| AC03 | An giữ đủ | Nhận O-A | Kế thừa quyền; bình H vẫn 2, không thành 4 |
| AC04 | Phản hồi mất | Gửi PI-A/v7 lại | Cùng đơn, một bộ giữ, một lượt ưu đãi |
| AC05 | Cùng mã, giỏ đổi | Gửi lại | Xung đột, không sửa ngầm đơn/quyền cũ |
| AC06 | Bình không giữ được | Thu PAY-B muộn | Không chiếm quyền An; một nghĩa vụ hoàn 220.000 |
| AC07 | An còn 2 chưa xuất | Hủy 1 | H giảm 1, P không tăng; hoàn 180.000 |
| AC08 | Hủy chưa chốt | Chi xin phần dự kiến nhả | Không cấp dựa vào lời hứa nhả |
| AC09 | Hủy đã hiệu lực | Cấp Chi 1 | H nguồn về 2; không dùng phần đã xuất |
| AC10 | Quyền chuyển theo đơn | Hết hạn phiên cũ | Không nhả quyền O-A |
| AC11 | An còn giữ 1 | Xuất X-A-BT | H giảm 1, X tăng 1; A không đổi |
| AC12 | Xuất đã áp dụng | Bản tin mới cho chứng từ cũ | Không giảm P hoặc tăng X thêm |
| AC13 | Chấp thuận trả | Chưa nhận kho | Không tăng P, C, A |
| AC14 | Nhận chờ kiểm tra | Tính tồn | P và N cùng tăng 1; A vẫn 0 |
| AC15 | Trả đạt | Cho bán lại | R_ok tăng 1, A tăng 1, X không giảm |
| AC16 | Nhận/kiểm tra/hoàn đã ghi | Tin lặp | Không thêm tồn, quyền hoàn hoặc tiền hoàn |

Ca chỉ PASS khi lượng và liên kết đúng; nhãn “thành công” hay phản hồi kỹ thuật thành công không thay các phép kiểm tra.

## Lỗi thường gặp và cách sửa

| Cách sai | Hệ quả | Cách sửa |
| :--- | :--- | :--- |
| Chỉ nhìn tồn cuối không âm | Bỏ mốc cấp vượt rồi hủy bù; số cuối che lịch sử cam kết sai | Tính C − X − H sau từng quyết định và báo mốc âm đầu, kể cả sau đó đã cân |
| Cộng bình và túi để xét đủ hàng | Đủ tổng số món nhưng thiếu đúng bình khách mua | Tách sổ theo mã/nguồn/chất lượng; chỉ phương án đủ từng phần bắt buộc mới được nhận |
| So mọi cấp lịch sử với tồn đầu | Báo nhầm bán vượt khi An đã nhả rồi Chi mới được cấp | So H hiện hành + X với C ở từng mốc; giữ tham chiếu E08 → E09 |
| Trừ giữ tạm và giữ theo đơn độc lập | Cùng một nhu cầu chiếm nguồn hai lần dù chỉ có một đơn | Kế thừa/thay thế có liên kết quyền và phiên; nghiệm thu E04 vẫn H = 2 |
| Hủy một bình làm P tăng một | Tạo vật lý chưa nhập, có thể bán cả phần không tồn tại | Chỉ giảm H và tăng phần đã nhả của quyền chưa xuất; P, C không đổi |
| Vừa giảm X vừa tăng R_ok khi nhận trả đạt | Một bình trả bị tính thành hai nguồn mới | Giữ X lũy kế và chỉ tăng R_ok đúng chứng từ chất lượng; chọn một mô hình nhất quán |
| Đưa hàng chờ kiểm tra vào nguồn nhận mới | Hứa lại một bình chưa biết còn bán được không | Nhận tăng đồng thời P/N; chỉ quyết định đạt riêng mới giảm N, tăng R_ok |
| Tiền muộn làm người thua thắng lại hàng | Tước quyền An hoặc hứa chồng chiếc cuối cho Bình | Gắn thu muộn với nghĩa vụ hoàn riêng; không hồi sinh giữ cũ hoặc lấy quyền người khác |
| Xếp thứ tự tin tới thay thứ tự chốt | Tác vụ hết hạn cũ có thể nhả quyền đã theo đơn | Kiểm mã quyền, phiên, tiền đề và thứ tự có thẩm quyền; chưa rõ thì đối chiếu |
| Chỉ dùng mã bản tin để chống lặp | Chứng từ cũ có mã tin mới vẫn cộng xuất hoặc nhận trả | Nhận diện cả tác động/chứng từ nguồn, không chỉ từng lần truyền |
| Thấy một mã đơn rồi kết luận an toàn | Một đơn vẫn có thể giữ hai lần, trừ hai lượt mã hoặc thu hai khoản thật | Đối chiếu riêng đơn–quyền hàng–ưu đãi–tiền và kết quả từng lần thử |
| Ép A âm về 0 hoặc tăng C để báo PASS | Che thiếu nguồn thật hoặc cam kết trùng đã phát sinh | Giữ số sai lệch, định vị tác động đầu và mở xử lý có chủ sở hữu; không sửa nguồn giả |

## Bài thực hành

Không cộng dữ kiện dưới đây vào ca An–Bình–Chi.

### Bài 1. Mốc sai dù số cuối đúng

C bằng 3, X và H bằng 0. Q1 cấp M2. Q2 cấp N2 từ bản đọc cũ. Q3 nhả N1. Q4 xuất M2. Không có nhập/trả/giảm nguồn. Lập H/X/A; tìm mốc vi phạm đầu. Q2 phải kiểm điều kiện nào nếu N chỉ nhận đủ hai?

<details>
<summary>Tự đối chiếu bài 1</summary>

| Mốc | H | X | A |
| :--- | ---: | ---: | ---: |
| Đầu | 0 | 0 | 3 |
| Q1 | 2 | 0 | 1 |
| Q2 | 4 | 0 | −1 |
| Q3 | 3 | 0 | 0 |
| Q4 | 1 | 2 | 0 |

Q2 vi phạm đầu; Q3 không xóa lịch sử. Tại điểm chốt Q2 chỉ còn A = 1 nên không cấp 2. Nếu chính sách N mua trọn, từ chối/chờ phù hợp, không tự cấp 1 rồi nói thành công. Chuỗi sửa là kết quả dự kiến khác, không ghi đè chuỗi lỗi quan sát.

</details>

### Bài 2. Gửi lại và cấp nguồn mới

C bằng 2. M đã được cấp H-M2, chưa xuất; gửi lại cùng yêu cầu. M hủy hợp lệ 1, N được cấp 1. Hết hạn phiên cũ H-M xuất hiện; cuối cùng M và N mỗi người xuất 1. Lập sổ, nêu tổng cấp lịch sử, điều kiện nhận biết tác vụ cũ và lý do không bán vượt.

<details>
<summary>Tự đối chiếu bài 2</summary>

Cấp M2: H = 2, A = 0; gửi lại không đổi. Nhả M1: H = 1, A = 1. Cấp N1: H = 2, A = 0. Tác vụ cũ không đổi nếu đối chiếu đúng phiên và phạm vi không còn thuộc điều kiện hết hạn. M rồi N xuất: H lần lượt 1/0, X lần lượt 1/2, A luôn 0.

Cấp lịch sử 3 gồm M2 và N1; một phần M đã nhả trước N nên H+X chưa từng vượt 2. Cần mã quyền, phần lượng, phiên tác vụ, quyết định hủy và phiên hiện hành; không suy cũ chỉ vì đến sau. Chưa xác minh thì đối chiếu, không tự nhả/cấp.

</details>

### Bài 3. Trả hàng tạo nguồn ở đâu?

P đầu bằng 8, N bằng 2, B bằng 1, H bằng 0. Giữ 4 rồi xuất 4. Khách xin trả 2, kho nhận đủ 2; một đạt, một hỏng. Mỗi món thực trả 150.000, chính sách duyệt hoàn cả hai, không phí hoàn. Tính A ở từng bước; dựng C/X/H cuối; tính tiền hoàn và giải thích chênh lượng bán lại.

<details>
<summary>Tự đối chiếu bài 3</summary>

A đầu 5, sau giữ 1. Xuất làm P = 4, H = 0, A vẫn 1. Xin trả không đổi kho. Nhận 2 chờ: P = 6, N = 4, B = 1, A = 1. Một đạt rời N, một hỏng tiếp tục bị chặn: N = 3, A cuối bằng 2.

C0=5, R_ok=1, C=6, X=4, H=0 nên A=2. Hoàn 300.000 nhưng chỉ một món tăng nguồn bán. Quyền lợi tiền và điều kiện chất lượng là hai quyết định riêng, không nhập cả hai vào bán để ép bằng nhau.

</details>

### Bài 4. Bàn giao tranh món cuối và tiền muộn

Nguồn có một bình và ba áo được bán. M xác nhận một bình 200.000, hai áo 300.000/chiếc, giảm cấp đơn 80.000 theo tỷ trọng giá gốc, phí 20.000. M thắng đủ hàng, nhận đơn và thu đúng tổng. N không giữ được bình nhưng thu muộn 220.000, phải hoàn đủ. M nhận đủ rồi trả một áo; không xét lại mã, không hoàn phí, áo đang chờ kiểm tra.

Nộp bảng quyền theo mã, tiền từng đơn vị, tổng thu/hoàn/ròng, tồn sau nhận trả và bốn tiêu chí: tranh chấp, gửi lại, tiền muộn, chất lượng.

<details>
<summary>Tự đối chiếu bài 4</summary>

Tiền gốc 800.000, giảm 80.000, hàng thực trả 720.000, cộng phí thành 740.000. Bình giảm 20.000, thực trả 180.000. Hai áo giảm 60.000, mỗi áo thực trả 270.000.

M hoàn 270.000, ròng 470.000. N thu/hoàn 220.000, ròng 0. Tổng thu 960.000, hoàn 490.000, ròng 470.000. Không dùng giá 180.000 của bình M làm căn cứ hoàn N.

Bình cấp M 1, N 0; sau xuất X = 1 và khả dụng bằng 0. Áo có C0 = 3, giữ 2 rồi xuất 2, khả dụng bằng 1. Nhận áo chờ không tăng R_ok; X = 2, H = 0, A = 1. Không phục hồi quyền gốc đã xuất.

Bốn tiêu chí mẫu:

1. Bình có nguồn 1, khi M/N cạnh tranh thì chỉ M được cấp trong nhánh đã chốt, tổng giữ không vượt 1.
2. M đã được nhận, khi cùng lần mua/nội dung gửi lại thì trả cùng đơn, không thêm giữ, lượt mã hoặc khởi tạo thu độc lập.
3. N thu 220.000 không có hàng, khi đối chiếu thì một nghĩa vụ hoàn đủ, không chiếm quyền M; tin hoàn lặp không tăng hoàn.
4. Áo nhận chưa có chất lượng, khi tính tồn thì ngoài nguồn bán; chỉ kết luận đạt mới tạo tác động tăng nguồn tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng cấp bình lũy kế bằng 3 trong ca chính không tự chứng minh đã bán vượt nguồn đầu kỳ 2?
2. Vì sao bảng nguồn đúng ở mốc cuối vẫn chưa đủ để kết luận cả chuỗi an toàn?
3. Một bản tin mới có mã khác có nhất thiết đại diện cho một biến động xuất mới không? Cần đối chiếu gì?
4. Vì sao E04 chuyển giữ tạm sang đơn không làm A giảm thêm, nhưng E12 xuất cũng không làm A tăng?
5. Ở một ca độc lập, khách đã được hoàn đủ khoản thu nhưng chưa rõ kết quả nhả quyền tại nguồn. Có thể dùng việc hoàn tiền để kết luận hàng đã rảnh không?
6. Nếu nguồn đủ điều kiện thực tế bị giảm sau lúc đơn đã được nhận, lời chứng minh trước đó còn cho phép báo mọi nghĩa vụ vẫn được bảo đảm không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không. Tổng cấp là lịch sử các quyền từng được mở, không phải lượng cùng tồn tại. An nhả một ở E08 rồi Chi mới được cấp tại E09; ở mọi tiền tố, H đang hiệu lực cộng X chưa vượt C. Phải giữ cả bằng chứng thứ tự nhả–cấp, không chỉ số tổng 3.
2. Một quyền có thể được cấp vượt rồi bị hủy bù trước mốc cuối. Vi phạm xảy ra ngay lúc cam kết vượt nguồn và có thể đã gây hại; kiểm từng tiền tố mới tìm được thời điểm đầu cùng quyết định gây sai.
3. Không. Cùng chứng từ xuất có thể được thông báo nhiều lần bằng mã truyền khác nhau. Cần nối mã chứng từ, phạm vi dòng/nguồn/phần lượng, loại tác động và phiên đã áp dụng; hai chứng từ xuất thật khác nhau cũng không được gộp chỉ vì cùng lượng.
4. E04 kế thừa cùng quyền nên H không tăng và không chiếm thêm nguồn. E12 chuyển một đơn vị từ H sang X đồng thời vật lý rời kho; tổng H + X không đổi, nên A không tự tăng. Phân bổ lấy hàng không được tạo một khoản trừ độc lập cho cùng nhu cầu.
5. Không. Hoàn xác nhận nghĩa vụ tiền đã xử lý, không phải bằng chứng biến động giữ tại nguồn. Phải xác minh đúng quyền/phần lượng đã được nhả hoặc còn hiệu lực; trước khi có kết luận không được vừa bán tiếp như đã nhả vừa giữ cam kết cũ như chưa nhả.
6. Không. Phạm vi chứng minh dựa trên nguồn và biến động đã xác minh. Giảm nguồn mới phải được ghi vào D và kiểm lại phần thiếu bảo đảm; sau đó tìm nguồn thay, thỏa thuận đổi cam kết hoặc hủy/hoàn. Không tăng C giả hay xóa quyền cũ để giữ biểu thức đẹp.

</details>

## Checklist nghiệm thu

- [ ] Chốt riêng BT-500/K1 và TU-100/K1, chỉ rõ N và B không chồng lấn.
- [ ] Dựng đủ E00–E19 theo thứ tự quyết định có hiệu lực, không thay bằng thời điểm màn hình nhận tin.
- [ ] Tính C − X − H ở mọi tiền tố và nêu mốc vi phạm đầu nếu có, không chỉ kiểm số cuối.
- [ ] Chứng minh E04 kế thừa quyền của An, E05 gửi lại không tạo giữ mới hoặc lượt ưu đãi mới.
- [ ] Truy E08 nhả đúng một bình chưa xuất và chứng minh E09 của Chi xảy ra sau phần nhả hiệu lực.
- [ ] Đối chiếu từng quyền theo G = H + U + X, không cộng mọi cấp lịch sử thành giữ đồng thời.
- [ ] Liên kết ba chứng từ xuất đúng mã/dòng/phần lượng; xuất làm giảm H và tăng X, không tự mở khả dụng.
- [ ] Kiểm tác vụ hết hạn phiên cũ không nhả quyền theo đơn và thông báo lặp không lặp tác động.
- [ ] Tách chấp thuận trả, nhận chờ và kiểm tra đạt; không giảm X khi tăng R_ok cho một bình bán lại.
- [ ] Đối chiếu cuối ca chính bình A = 1, túi A = 3; thử riêng nhánh bình trả hỏng có A = 0.
- [ ] Nối hoàn An 180.000 + 180.000 với hai căn cứ khác nhau, hoàn Bình 220.000 riêng; tổng thu 910.000, hoàn 580.000, ròng 330.000.
- [ ] Ghi phần thiếu bằng chứng hoặc nghĩa vụ còn mở cùng chủ sở hữu; bản bàn giao không chứa dữ liệu thanh toán nhạy cảm không cần thiết.

## 11. Tổ chức phiên nghiệm thu

Trước chạy, thống nhất nguồn đầu, mức dự phòng/chất lượng và danh tính lần mua. Nêu rõ phần giả lập và nguồn thật. Không dùng tiền hay đơn khách thật chỉ để tạo tranh chấp.

Trong lượt, lưu đầu vào, thứ tự quyết định nguồn và ảnh chụp sau tác động. Hai yêu cầu tiếp nhận gần nhau chưa phải tiêu chí PASS; tiêu chí là quyền, kết quả từng yêu cầu và bất biến không bị phá.

| Nhóm kết luận | Ví dụ | Cách báo |
| :--- | :--- | :--- |
| Đã chứng minh trong phạm vi | Mọi tiền tố đúng, liên kết đủ | PASS kèm bảng và chứng từ |
| Đã thấy vi phạm | Cấp khi A = 0, nhả quyền xuất, nhập lặp | FAIL mốc đầu, tác động và đầu vào |
| Chưa đủ bằng chứng | Không rõ kết quả nguồn hoặc phiên | Chưa kết luận, nêu phần đối chiếu và chủ sở hữu |

Không gộp “chưa thấy lỗi” với “đã chứng minh”. Nguồn đổi ngoài ca phải tách biến động và tính lại, không bỏ vì làm bảng khó giải thích.

Tổng kết phải nêu số lần mua, số quyền thực sự, ai bị từ chối, khoản thu muộn, phần nhả/xuất/nhận có đúng một tác động không và nghĩa vụ tiền/chất lượng còn mở. Bản xuất phục vụ kiểm chứng chỉ chứa thông tin cần thiết theo vai trò, không kèm dữ liệu thanh toán nhạy cảm.

## 12. Kết luận

Trong ca An–Bình–Chi, chỉ hai bình đầu kỳ cùng được sử dụng. An nhả thì Chi mới có quyền; chuyển tạm sang đơn không trừ lần hai; xuất đổi hình thức sử dụng nguồn chứ không mở khả dụng; trả chỉ tăng nguồn bán sau kiểm tra đạt. Mọi tiền tố giữ H + X ≤ C và hai sổ vật lý/quyền giải thích được số cuối.

Cuối ca có một bình và ba túi khả dụng, không còn giữ chưa xuất; thu ròng 330.000 sau khi các hoàn hoàn tất. Các số đáng tin vì truy được từng quyết định, chứng từ và phần lượng, không phải vì màn hình cuối màu xanh.

Khi lập chuỗi mới, bắt đầu bằng bốn câu hỏi: **bảo vệ nguồn nào, ai được chốt, tác động nào chỉ xảy ra một lần và bằng chứng nào cho phép mở thêm nguồn bán?** Trả lời rồi mới dùng số cuối xác nhận lời giải.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Đối chiếu ý nghĩa tồn vật lý, phần đã cam kết, phần không được bán và khả dụng; công thức C/H/X của bài là mô hình nghiệm thu đã khai báo, không phải tên trường bắt buộc của Shopify.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách nhận diện yêu cầu gửi lại và nội dung thay đổi để kiểm riêng tác động tiền; không dùng bảo đảm của một API thay cho chứng minh giữ tồn hoặc lượt ưu đãi.
3. [Amazon Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra danh tính yêu cầu, ý định khác nhau và yêu cầu đến muộn khi xây bảng bằng chứng chống tác động lặp; thời hạn và chính sách nhận đơn vẫn phải do ca nghiệp vụ chốt.
