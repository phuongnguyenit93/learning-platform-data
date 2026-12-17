# Nghiệm thu việc gửi lại yêu cầu trong từng điểm gián đoạn khi đặt hàng

> **Trọng tâm bài học:** Xây dựng ma trận gửi lại tại từng ranh giới đã tiếp nhận, giữ hàng, giữ mã, chấp nhận đơn và xử lý tiền để đối chiếu đủ tác động của cùng một lần mua. **Nguyên tắc cốt lõi:** Chứng minh bằng quyết định và các sổ hiệu lực, không lấy một mã đơn hoặc một màn hình thành công thay cho bằng chứng hàng, ưu đãi và tiền không bị nhân đôi.

## Mục tiêu học tập

- Phân chia điểm gián đoạn theo tác động đã có bằng chứng và phản hồi chưa được nhận, thay vì chỉ theo số bước giao diện.
- Thiết kế ca nghiệm thu cho bản gửi lại tương đương, xung đột dữ kiện và lần mua thêm có xác nhận riêng.
- Đối chiếu độc lập cam kết đơn, giữ tồn, quyền ưu đãi, thu và hoàn ở mỗi cửa phục hồi.
- Phân xử kết quả tạm, kết quả cuối và ngoại lệ khi giữ quyền hoặc giao dịch tiền chưa rõ.
- Kiểm chứng bộ ca cạnh tranh, thu muộn và hậu mãi bằng tiêu chí Given–When–Then có số liệu cuối tính lại được.

## 1. Bài toán nghiệm thu: một mã đơn chưa chứng minh chỉ có một lần mua

Khách bấm xác nhận mua, màn hình quay một lúc rồi báo mất kết nối. Khách bấm lại. Hệ thống trả về cùng một mã đơn, nên nhóm dự án kết luận đã chống tạo trùng thành công. Tuy nhiên, kho đang giữ hai phần hàng cho đơn đó, mã giảm giá bị dùng hai lượt và cổng thanh toán có hai khoản thu. Kiểm tra riêng số lượng đơn đã bỏ sót gần như toàn bộ thiệt hại nghiệp vụ.

Mục tiêu của bài này là xây dựng bộ nghiệm thu cho việc gửi lại tại **từng điểm có thể mất phản hồi hoặc dừng xử lý trong hành trình đặt hàng**. Mỗi điểm phải trả lời được ba câu hỏi:

- Trước gián đoạn, sự thật nghiệp vụ nào đã được ghi nhận và có bằng chứng?
- Khi nhận lại cùng lần xác nhận mua, hệ thống phải trả lời và tiếp tục phần nào?
- Sau phục hồi, những sổ hàng, ưu đãi, tiền và thông báo nào chứng minh không có tác động thừa hoặc nghĩa vụ bị mất?

“Gửi lại an toàn” không có nghĩa mọi lần gửi đều trả tức thì cùng một chuỗi văn bản. Nếu lần đầu đang xử lý, phản hồi hợp lệ có thể là đang kiểm tra. Nếu lần mua đã được chấp nhận, phản hồi phải dẫn về chính đơn đó. Nếu đã có quyết định từ chối cuối cùng, bản gửi lại không được tự biến thành một lần mua mới chỉ vì hiện tại đã có hàng.

Bài tập trung vào đặc tả và nghiệm thu nghiệp vụ thương mại điện tử, không chọn cơ sở dữ liệu, giao thức hàng đợi hay cách cài đặt khóa. Các mã và chính sách dưới đây là dữ kiện giả định để kiểm thử; dự án thật cần chốt chính sách tương ứng trước khi coi một kết quả là đúng.

## 2. Chốt hợp đồng nghiệp vụ trước khi lập ca gián đoạn

### 2.1. Một lần xác nhận mua là gì?

Một lần xác nhận mua gồm danh tính lần xác nhận, chủ thể được phép sử dụng, cửa hàng hoặc phạm vi bán, bản dữ kiện khách đã đồng ý và kết quả nghiệp vụ của lần đó. Các lần truyền qua mạng chỉ là các lần tìm cách giao cùng ý định tới hệ thống.

Trong bài, `K-2012-A` nhận diện lần xác nhận mua của khách A cho giỏ phiên bản `v7` tại cửa hàng `SHOP-01`. Một lần truyền có thể có mã theo dõi riêng nhưng không được dùng mã theo dõi đó để mặc nhiên tạo danh tính mua mới.

| Đối tượng | Câu hỏi phải trả lời | Điều không được suy ra |
| :--- | :--- | :--- |
| Lần xác nhận `K-2012-A` | Khách đang xác nhận lần mua nào? | Mỗi lần nhận lại là một lần mua thêm |
| Bản xác nhận `v7` | Khách đồng ý dòng, lượng, giá, ưu đãi và giao hàng nào? | Giỏ hiện hành luôn bằng bản đã xác nhận |
| Lần truyền `TX-A1`, `TX-A2` | Đường đi nào mất phản hồi hoặc phải kiểm tra? | Hai lần truyền cho phép giữ hai phần hàng |
| Đơn `O-2012` | Cam kết bán nào đã được chấp nhận? | Có mã đơn là đã thu tiền |
| Quyền giữ hàng | Phần lượng nào đang được dành cho lần mua hoặc đơn? | Tồn bị giảm là bằng chứng hàng đã giao |
| Quyền dùng ưu đãi | Hạn mức nào đang giữ hoặc đã dùng? | Có mã ưu đãi trong giỏ là còn quyền sử dụng |
| Nghĩa vụ thanh toán | Đơn cần được đáp ứng bao nhiêu tiền? | Một lần thử thất bại xóa một khoản thu đã thành công |
| Giao dịch thu | Tiền nào đã thu thực tế và từ đâu? | Mỗi thông báo thành công là một khoản thu mới |

### 2.2. Chính sách của ca tham chiếu

Để kết quả kiểm thử không phụ thuộc cách hiểu của từng người, nhóm dự án chốt các điều kiện sau:

1. Khách xác nhận một bản giỏ cố định. Thay đổi lượng, địa chỉ làm thay phí hoặc điều kiện ưu đãi phải được xử lý như thay đổi dữ kiện, không âm thầm ghép vào lần xác nhận cũ.
2. Hàng và quyền dùng mã được kiểm tra, giữ theo phạm vi lần mua trước khi cửa hàng chấp nhận đơn. Một hồ sơ đang chuẩn bị có thể có mã theo dõi nhưng chưa được gọi là đơn đã chấp nhận.
3. Điểm chấp nhận tạo cam kết `O-2012` với tổng giá đã chốt, liên kết giữ hàng và quyền ưu đãi. Có thể chấp nhận đơn trong trạng thái chờ thanh toán. Vì vậy, **đơn được chấp nhận** và **đã thanh toán** là hai kết quả khác nhau.
4. Trong cửa chờ thanh toán của ca, đơn đã chấp nhận và quyền giữ còn hiệu lực được phục hồi về cùng mã đơn. Bài không giả định mọi đơn chưa trả tiền tồn tại vô thời hạn.
5. Một nghĩa vụ thanh toán của ca chỉ cần thu 930.000 đồng. Không khởi tạo thêm một lần thử thu độc lập khi lần hiện tại còn chưa rõ kết quả.
6. Nếu chưa chấp nhận đơn và quyết định cuối cùng là không thể hoàn tất việc mua, các quyền chuẩn bị phải được giải phóng hoặc chuyển thành ngoại lệ có người xử lý. Không được báo đã giải phóng khi chưa có bằng chứng.
7. Sau khi đơn đã chấp nhận, muốn hủy phải qua quy trình hủy có điều kiện. Mất kết nối không tự hủy đơn, không tự nhả hàng và không tự hoàn tiền.
8. Mã đã dùng trong ca không được hoàn lượt chỉ vì khách trả một phần sau giao. Khoản hoàn dùng tiền thực trả đã phân bổ, không dùng giá danh mục mới.
9. Chỉ trả kết quả hoặc thông tin đơn cho đúng chủ thể và phạm vi được phép. Biết khóa không thay thế quyền truy cập.
10. Hết cửa phục vụ phản hồi đầy đủ không đồng nghĩa được quên mọi bằng chứng và tạo lại đơn từ khóa cũ. Trường hợp không thể tự khôi phục phải có kết quả kiểm tra hoặc xử lý rõ ràng, không đoán rằng lần mua đã thất bại.

Các điều kiện này là hợp đồng của bài, không phải quy tắc bắt buộc cho mọi mô hình bán hàng. Nếu doanh nghiệp chỉ chấp nhận đơn sau khi thu tiền hoặc cho phép đặt trước không giữ hàng, cần thay bộ điều kiện và toàn bộ kết quả mong đợi liên quan; không trộn hai mô hình trong một bảng nghiệm thu.

## 3. Bộ dữ kiện chung và các sổ cần đối chiếu

### 3.1. Giá, lượng và tiền đã được khách xác nhận

Khách A xác nhận `K-2012-A` cho giỏ `v7`:

| Dòng | Sản phẩm | Số lượng | Đơn giá | Tiền trước giảm | Giảm phân bổ | Tiền hàng phải trả |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `L1` | Đèn bàn | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| `L2` | Ấm đun | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| Tổng | | 3 | | 1.000.000 | 100.000 | 900.000 |

Phí giao toàn đơn là 30.000 đồng, không giảm và không hoàn trong ca trả một phần. Tổng khách xác nhận phải trả:

```text
1.000.000 − 100.000 + 30.000 = 930.000 đồng
```

Mỗi đèn chịu 30.000 đồng giảm, nên tiền thực trả của một đèn là 270.000 đồng. Thuế đã được xử lý trong đơn giá của dữ kiện; không cộng một khoản thuế mới ngoài đề. Mọi ví dụ gián đoạn sử dụng cùng bản giá này trừ khi ghi rõ là ca độc lập.

### 3.2. Hàng và hạn mức ưu đãi

Trước ca kiểm thử độc lập, kho có hai đèn và một ấm dành cho bán. Mã `MA100` còn đúng một lượt sử dụng trong phạm vi đã chốt. Không có quyền giữ nào của ca khác.

Nếu A thắng đủ hàng và lượt mã, trạng thái chuẩn sau chấp nhận nhưng trước xuất kho là:

| Sổ | Trạng thái mong đợi |
| :--- | :--- |
| Đơn được chấp nhận | Một đơn `O-2012`, bản chấp nhận `v7`, tổng 930.000 |
| Giữ hàng có hiệu lực | Đèn 2, ấm 1, đều liên kết về A và `O-2012` |
| Hàng còn khả dụng để bán cho người khác | Đèn 0, ấm 0 |
| Quyền ưu đãi | Một lượt được chuyển sang đã dùng cho `O-2012`, không còn một lượt giữ độc lập của cùng lần mua |
| Tiền đã thu trước thanh toán | 0 |
| Số còn phải thanh toán | 930.000 |

Một quyền giữ chuyển từ hồ sơ chuẩn bị sang đơn có thể có nhiều bản ghi lịch sử. Điều cần nghiệm thu là **chỉ một quyền hiệu lực cho đúng phần lượng**, không ép mọi thiết kế chỉ được có một hàng dữ liệu vật lý.

### 3.3. Đối chiếu tiền sau thu và sau trả một phần

Khi khoản thu `CH-2012-1` thành công 930.000 đồng, số phải trả còn lại bằng 0. Nếu sau giao khách trả một đèn và đủ điều kiện hoàn, nghĩa vụ hoàn là 270.000 đồng.

```text
Thu thành công:                 930.000
Hoàn thành công một đèn:        270.000
Thu ròng:                      660.000

Hàng khách giữ:
  một đèn                      270.000
  một ấm                       360.000
Phí giao không hoàn:             30.000
Đối chiếu:                     660.000
```

Khoản hoàn đang chờ không được trừ vào số đã hoàn thành công. Nó vẫn chiếm phần hạn mức đang xử lý và không được tạo thêm một nghĩa vụ hoàn mới chỉ để thử lại khi chưa biết kết quả.

## 4. Chia hành trình thành các điểm gián đoạn có ý nghĩa

Không đặt tên ca chỉ bằng “mạng lỗi ở bước 3”. Số bước trên màn hình có thể đổi, còn ranh giới nghiệp vụ phải giải thích được bằng chứng nào đã tồn tại.

| Điểm | Sự thật đã được xác nhận trước gián đoạn | Việc chưa được phép kết luận |
| :--- | :--- | :--- |
| `P0` | Chưa có bằng chứng hệ thống tiếp nhận lần xác nhận | Không khẳng định chắc yêu cầu chưa từng đến chỉ vì trình duyệt không nhận được trả lời |
| `P1` | Đã nhận `K-2012-A`, xác lập dữ kiện của lần mua; đang xử lý | Chưa có cam kết đơn, chưa thể báo đặt hàng thành công |
| `P2` | Giữ hàng đã thành công; chưa có quyền ưu đãi cuối cùng và chưa chấp nhận đơn | Giữ hàng không đủ để cam kết giá có mã |
| `P3` | Đủ quyền chuẩn bị hàng và ưu đãi, chưa qua điểm chấp nhận | Không tự coi hồ sơ chuẩn bị là đơn đã chấp nhận |
| `P4` | Đã chấp nhận `O-2012`, phản hồi cho khách bị mất | Không tạo thêm đơn, không tính lại giá bằng giỏ mới |
| `P5` | Đã gửi yêu cầu thanh toán, chưa rõ kết quả của lần thử hiện tại | Không coi là chưa thu hoặc cho phép thu lần khác không kiểm tra |
| `P6` | Nguồn tiền đã xác nhận thu thành công, bản chiếu đơn chưa cập nhật | Không xóa tiền thật vì màn hình còn ghi chờ |
| `P7` | Đã ghi nhận thu, chưa gửi hoặc chưa xác nhận giao thông báo | Không gửi lại mua để sửa lỗi thông báo |
| `P8` | Đã giao hàng; về sau có yêu cầu trả/hoàn | Bản gửi lại đặt hàng không được mở lại giao hoặc lặp hoàn |

`P0` cần đặc biệt thận trọng. Trong thử nghiệm có kiểm soát, người kiểm thử có thể biết yêu cầu chưa tới nhờ bằng chứng tại biên tiếp nhận. Trong vận hành thật, khách chỉ thấy mất mạng thì thường không có bằng chứng đó. Luồng hướng dẫn khách phải tìm lại cùng lần xác nhận, không bắt họ tự kết luận rồi đổi khóa mua.

Một điểm cũng cần tách **hai phía**: trước tác động và sau tác động nhưng trước khi bên gọi nhận được xác nhận. Giữ hàng chưa chạy khác giữ đã chạy nhưng phản hồi mất. Nếu gộp hai phía, ca sẽ không phát hiện việc gọi lại tạo thêm quyền giữ.

Sơ đồ sau giúp chọn nhánh nghiệm thu theo bằng chứng. Mỗi nhánh phải kiểm tra lại các sổ liên quan, không chỉ xem nhãn cuối.

```mermaid
flowchart TD
    A["Nhận bản gửi lại của một lần xác nhận"] --> B{"Đúng chủ thể, phạm vi và dữ kiện?"}
    B -- "Không" --> C["Từ chối truy cập hoặc báo xung đột, không tác động mua"]
    B -- "Có" --> D{"Đã có quyết định chấp nhận?"}
    D -- "Chưa" --> E{"Quyền hàng và mã đã rõ?"}
    E -- "Chưa" --> F["Xác minh cùng quyền, không tạo quyền độc lập"]
    F --> G{"Đủ điều kiện và còn hiệu lực?"}
    E -- "Đã rõ" --> G
    G -- "Có" --> H["Chấp nhận đúng một đơn và chuyển quyền hợp lệ"]
    G -- "Không" --> I["Kết luận từ chối, theo dõi nhả quyền hoặc ngoại lệ"]
    D -- "Có" --> J["Dẫn về cùng đơn và bản xác nhận gốc"]
    H --> J
    J --> K{"Giao dịch tiền hiện tại đã rõ?"}
    K -- "Chưa" --> L["Bảo vệ nghĩa vụ, tra kết quả, không thu độc lập lần nữa"]
    K -- "Đã rõ" --> M["Đối chiếu nguồn thu, hoàn và tình hình hiện tại"]
    L --> N["Kết thúc bằng bằng chứng hoặc ngoại lệ có trách nhiệm"]
    M --> N
    I --> N
```

## 5. Mẫu một ca nghiệm thu đủ sức phân xử

Mỗi ca nên có dữ kiện, thao tác và bằng chứng đầu ra; không chỉ có câu “không tạo trùng”. Mẫu sau có thể được dùng thống nhất cho mọi điểm:

| Thành phần | Nội dung phải ghi |
| :--- | :--- |
| Danh tính và phạm vi | Khóa lần xác nhận, khách, cửa hàng, bản dữ kiện, quyền truy cập |
| Tiền điều kiện | Tồn bán, hạn mức mã, giá, đơn và giao dịch đã có; ca độc lập hay tiếp nối |
| Điểm dừng | Tác động nào đã có bằng chứng; phản hồi nào chưa đến; phần nào chưa chạy |
| Hành động gửi lại | Cùng hay khác khóa; cùng hay khác dữ kiện; có đồng thời hay không |
| Phản hồi tức thời hợp lệ | Cùng kết quả, đang xử lý, xung đột, từ chối hoặc chờ đối soát; không hứa vượt chứng cứ |
| Kết quả sau phục hồi | Đơn, lượng giữ, quyền mã, tiền và ngoại lệ sau khi xử lý ổn định |
| Bằng chứng | Liên kết giữa yêu cầu, quyết định, quyền giữ, khoản thu và lịch sử xử lý |
| Tiêu chí kết thúc phép thử | Hết cửa xử lý đã quy ước hoặc đã có kết luận nghiệp vụ; không dùng thời gian chờ tùy ý |

Ví dụ cho `P4`:

**Cho trước:** A đã có quyết định chấp nhận `O-2012` cho `K-2012-A/v7`, tổng 930.000, giữ đúng 2 đèn và 1 ấm, mã dùng một lượt; chưa thu tiền. Phản hồi chấp nhận không tới trình duyệt.

**Khi:** A gửi lại `K-2012-A/v7` hai lần, trong khi một tác vụ khôi phục cũng tìm kết quả.

**Thì:** mọi đường phục hồi được phép đều dẫn về `O-2012`; không có đơn chấp nhận thứ hai, không giữ thêm hàng, không dùng thêm mã. Kết quả tạo đơn xác nhận bản `v7` và tổng 930.000; phần tình hình hiện tại thể hiện đang chờ thanh toán nếu vẫn đúng. Không báo đã thanh toán.

**Bằng chứng nghiệm thu:** danh tính lần mua liên kết một quyết định chấp nhận; quyền giữ hiệu lực không vượt dữ kiện; mã chỉ có một lượt dùng của A; tổng thu bằng 0; lịch sử hai lần hỏi lại có thể khác nhau nhưng không tạo thêm tác động.

Đối với xử lý bất đồng bộ, một phản hồi “đang kiểm tra” có thể đúng ở thời điểm đầu. Tuy nhiên, không được dùng phản hồi tạm thời đó để bỏ qua yêu cầu kết thúc: ca phải tiếp tục đến kết luận, hoặc đến ngoại lệ có chủ thể xử lý và phạm vi nghĩa vụ được bảo vệ.

## 6. Ma trận nghiệm thu gửi lại ở từng điểm gián đoạn

### 6.1. Trước khi có đơn được chấp nhận

Các hàng sau là ca độc lập, mỗi ca khởi tạo lại đúng bộ dữ kiện ở mục 3. Không cộng các quyền giữ từ ca này sang ca khác.

| Ca | Điểm và bằng chứng trước gửi lại | Kết quả mong đợi khi gửi lại cùng `K-2012-A/v7` | Kiểm tra bổ sung bắt buộc |
| :--- | :--- | :--- | :--- |
| `R00` | `P0`, thử nghiệm chứng minh chưa tiếp nhận và chưa có tác động | Xử lý lần mua theo điều kiện hiện tại; nếu đủ thì chỉ một quyết định chấp nhận | Không dùng “chưa nhận phản hồi” thay cho bằng chứng P0 |
| `R01` | `P1`, đã tiếp nhận, một nhánh đang chuẩn bị | Nhận diện cùng lần mua; chờ hoặc tiếp tục cùng quá trình, không tạo nhánh mua độc lập | Giữ hiệu lực và quyền mã không bị nhân theo số lần hỏi lại |
| `R02a` | Đã gửi đề nghị giữ, kết quả giữ chưa rõ | Xác định hoặc phục hồi tác động giữ của cùng lần mua trước khi phát sinh tác động khác | Không gọi thêm quyền giữ mới chỉ vì lần gọi đầu hết thời gian chờ |
| `R02b` | `P2`, đã có giữ 2 đèn và 1 ấm, phản hồi giữ bị mất | Dùng hoặc xác minh đúng quyền giữ đã có; tiếp tục kiểm tra mã nếu chính sách cho phép | Lượng giữ tổng vẫn 2 đèn và 1 ấm, không phải gấp đôi |
| `R03a` | Đã gửi giữ mã, kết quả chưa rõ | Xác định một quyền ưu đãi của A, không giữ thêm lượt bằng mã đề nghị khác | Một lượt còn lại không bị tính hai lần hoặc báo hết vì chính mình |
| `R03b` | `P3`, hàng và mã đã giữ, chưa chấp nhận | Chốt đúng một kết quả của lần mua; nếu đủ điều kiện thì chuyển quyền chuẩn bị sang đơn | Không đồng thời còn quyền giữ mã chuẩn bị và lượt đã dùng cùng chiếm hai hạn mức |
| `R03c` | Đã quyết định từ chối cuối cùng do mã không còn trước chấp nhận | Trả lại hoặc tra được kết luận từ chối của cùng lần mua; không tự biến thành đơn mới khi mã được bổ sung | Quyền giữ hàng của lần thất bại phải được giải phóng hoặc theo dõi ngoại lệ |

`R03c` không cấm khách mua tiếp. Nó yêu cầu tách hành vi mua tiếp có xác nhận mới khỏi bản phát lại của lần đã từ chối. Nếu doanh nghiệp cho phép thử lại cùng hồ sơ chưa có quyết định cuối, phải đặt tên trạng thái đúng; không vừa gọi là từ chối cuối cùng vừa âm thầm chấp nhận ở lần sau.

### 6.2. Sau chấp nhận và trong thanh toán

| Ca | Điểm và bằng chứng trước gửi lại | Phản hồi và kết quả mong đợi | Điều không được làm |
| :--- | :--- | :--- | :--- |
| `R04` | `P4`, chấp nhận đơn đã có, mất phản hồi cho khách | Trả về cùng `O-2012`, bản giá 930.000 và tình hình hiện tại | Tạo đơn mới, dùng giá mới hoặc giữ thêm hàng |
| `R05a` | `P5`, lần thanh toán đang xử lý/chưa rõ | Giữ một nghĩa vụ 930.000; tra hoặc chờ kết quả của lần thử đang có | Hiển thị chưa thu như một kết luận cuối; khuyến khích thu độc lập lần nữa |
| `R05b` | Lần thử đã được nguồn xác nhận thất bại cuối, chưa có khoản thu nào | Cho phép một lần thử thay thế theo hợp đồng thanh toán, vẫn trên `O-2012` | Tạo lại đơn và dùng lại mã vì muốn thanh toán lại |
| `R06` | `P6`, nguồn đã thu 930.000, trạng thái hiển thị chưa cập nhật | Đối chiếu đúng giao dịch và ghi nhận tác động một lần; cuối ca đã thu 930.000 | Thu thêm vì màn hình còn chờ hoặc đếm bản tin thành tiền |
| `R07` | `P7`, đã ghi thu, thông báo chưa tới khách | Cùng đơn đã thanh toán; xử lý nghĩa vụ thông báo riêng | Khởi động lại mua hoặc ghi thêm khoản thu để kích hoạt thông báo |
| `R08` | `P8`, đơn đã giao và hoàn một đèn đã thành công 270.000 | Kết quả tạo gốc vẫn là `O-2012/v7`; tình hình hiện tại thể hiện hậu mãi và thu ròng 660.000 | Giao lại, hoàn lại hoặc đổi tổng chấp nhận gốc thành 660.000 |

Một lần thử thay thế trong `R05b` không nhất thiết vi phạm chống trùng. Cần phân biệt **nhiều lần thử được kiểm soát cho một nghĩa vụ** với **nhiều khoản thu thật thừa**. Bộ nghiệm thu phải dùng bằng chứng kết quả cuối và liên kết nghĩa vụ, không chỉ đếm số yêu cầu mạng gửi đến bên thanh toán.

### 6.3. Hai kết quả có thể đều đúng ở các thời điểm khác nhau

Giả sử lần hỏi lại thứ nhất nhận “đang xử lý”, lần hỏi thứ hai nhận `O-2012` đã chấp nhận, lần hỏi thứ ba nhận cùng đơn đã thanh toán. Đây không tự động là lỗi không nhất quán. Ba phản hồi có thể phản ánh quá trình tiến lên hợp lệ.

Cần nghiệm thu riêng:

- **Kết quả tạo đơn gốc:** cùng danh tính, cùng quyết định chấp nhận, cùng bản xác nhận và giá đã chốt.
- **Tình hình hiện tại:** tiền, giao hàng, hủy, hậu mãi có thể tiến triển theo bằng chứng mới.
- **Nguồn của mỗi trường:** không ghép trạng thái tiền mới với số lượng cũ rồi trình bày như cùng một phiên bản chắc chắn.

Không buộc hệ thống phát lại nguyên văn câu “đang xử lý” mãi mãi. Ngược lại, không lấy lý do trả dữ liệu hiện tại để xóa kết luận gốc hoặc thay giá đơn đã chấp nhận.

## 7. Kiểm tra cạnh tranh: bản gửi lại đến trước khi nhánh cũ kết thúc

### 7.1. Hai bản cùng khóa, cùng nội dung

Tại `P2`, nhánh đầu đã giữ hàng nhưng chưa nhận kết quả giữ mã. Hai lần truyền tiếp theo đến gần nhau. Kết quả đạt phải có một quá trình nghiệp vụ thắng hoặc cùng dẫn về một kết luận; các nhánh còn lại không được tạo thêm tác động hiệu lực.

Một lịch diễn tiến để đặc tả nghiệm thu:

```text
T0: nhận TX-A1, K-2012-A/v7
T1: giữ hàng của A có hiệu lực
T2: TX-A2 và TX-A3 cùng tới khi kết quả giữ mã chưa rõ
T3: xác minh một quyền mã của A
T4: chấp nhận O-2012 một lần
T5: các lần hỏi lại cùng nhận hoặc tra được O-2012
```

Cần kiểm tra cả khi `TX-A2` kết thúc trước `TX-A1`. Bản đến trước không nhất thiết trả lời trước; thứ tự phản hồi không được tạo một quyết định mua thứ hai.

### 7.2. Cùng khóa nhưng dữ kiện đổi trong lúc đang xử lý

Tại `P2`, A sửa giỏ từ hai đèn xuống một đèn rồi gửi `K-2012-A/v8`. Đây không phải bản phát lại tương đương với `v7`.

Kết quả mong đợi của ca:

- Phát hiện khác biệt có ý nghĩa; trả xung đột hoặc hướng dẫn xác nhận lại theo hợp đồng.
- Không đổi quyền giữ đang phục vụ `v7` thành quyền của `v8` trong im lặng.
- Không trả đơn của `v7` như thể đơn đó đáp ứng đúng yêu cầu `v8`.
- Không tạo đơn mới bằng cách tự cấp khóa khác mà không có xác nhận mới của khách.
- Nếu khách muốn hủy kết quả `v7` đã được chấp nhận, phải kiểm tra điều kiện hủy của `O-2012`; việc giỏ hiện hành ít hàng hơn không phải lệnh hủy.

Bằng chứng nên chỉ ra dữ kiện hoặc phiên bản bị khác, nhưng không làm lộ thông tin đơn cho một chủ thể không có quyền.

### 7.3. Hai khách tranh sản phẩm và lượt mã cuối

Ca độc lập: A và B có hai lần xác nhận hợp lệ khác nhau. Mỗi người muốn một ấm cuối và mã còn một lượt. Người kiểm thử tạo thứ tự để A có đủ quyền và được chấp nhận; B không thắng quyền đó.

| Bên | Kết quả đặt hàng | Giữ ấm hiệu lực | Lượt mã dùng | Tiền thu được phép theo ca |
| :--- | :--- | ---: | ---: | :--- |
| A | Một đơn được chấp nhận | 1 | 1 | Đúng nghĩa vụ của đơn A |
| B | Không chấp nhận theo chính sách yêu cầu đủ hàng và mã | 0 sau xử lý bù | 0 | Không khởi tạo thu mới cho lần đã từ chối |

A gửi lại nhiều lần không được làm B nhận thêm một quyền. B gửi lại không được cướp quyền A đã hợp lệ. Nếu ở một lịch khác A giữ hàng còn B giữ mã, có thể chưa ai đủ điều kiện chấp nhận; hệ thống phải phục hồi hoặc giải phóng các quyền theo chính sách, không chấp nhận một đơn thiếu điều kiện chỉ để tránh chờ.

Bộ nghiệm thu không nên mặc định “người bấm trước luôn thắng” nếu doanh nghiệp chưa công bố cách xác lập thứ tự. Điều cần chứng minh là kết quả thắng có căn cứ và tổng quyền hiệu lực không vượt nguồn lực, không phải tự suy thứ tự từ đồng hồ trình duyệt.

## 8. Gián đoạn đi kèm hết hạn, bù trừ và tiền đến muộn

### 8.1. Mất phản hồi không tạo bằng chứng hết hạn

Nếu `O-2012` đã chấp nhận và đang trong cửa thanh toán, trình duyệt đóng không làm đơn hết hạn. Ngược lại, nếu quyết định hết hạn đã có hiệu lực, một bản gửi lại không được tự hồi sinh quyền giữ cũ.

Trong mỗi ca có hết hạn, cần chốt rõ đối tượng hết hạn: báo giá, quyền giữ hàng, quyền dùng mã, cửa thanh toán hay khả năng lấy lại phản hồi đầy đủ. Không dùng một cờ `expired` cho mọi đối tượng rồi suy hàng, mã và tiền đều đã kết thúc.

### 8.2. Bù đang thực hiện thì nhận lại yêu cầu

Ca độc lập tại `P3`: không thể chấp nhận đơn do một điều kiện bắt buộc thất bại. Đã có quyết định từ chối, đang nhả giữ hàng; kết quả nhả chưa rõ. Khách gửi lại cùng khóa.

Kết quả đạt:

1. Không mở lại quá trình mua chỉ vì yêu cầu mới đến.
2. Trả kết luận của lần mua cùng tình hình xử lý liên quan nếu khách được phép biết.
3. Không báo hàng đã khả dụng trước khi nhả hiệu lực được xác minh.
4. Không gửi thêm yêu cầu nhả độc lập khiến lượng khả dụng bị tăng hai lần.
5. Có ngoại lệ hoặc trách nhiệm xử lý nếu bù chưa hoàn tất trong cửa đã thỏa thuận; không để quyền giữ vô thời hạn mà không ai biết.

Lịch sử có thể chứa nhiều lần truyền nhả và nhiều lần kiểm tra. Điều kiện đạt là một tác động nhả đúng quyền, không phải chỉ có một bản ghi kỹ thuật.

### 8.3. Thu đến sau quyết định không còn chấp nhận giao

Ca độc lập: một đơn đang chờ thanh toán đã hết hạn hợp lệ, hàng được nhả và bán cho B. Sau đó có bằng chứng một khoản thu của A đã thành công trước khi hệ thống biết kết quả hoặc đến muộn theo nguồn tiền.

Không thể nghiệm thu bằng hai câu “khóa cũ bị chặn” và “không tạo thêm đơn”. Tiền thật của A vẫn cần được giải quyết.

Cần kiểm tra:

- Bằng chứng thu được ghi đúng giao dịch của A, không bị loại chỉ vì trạng thái đơn đã hết hạn.
- Không tự lấy lại ấm đã cấp hợp lệ cho B và không phục hồi giữ cũ vượt tồn.
- Theo chính sách ca, xác lập nghĩa vụ hoàn cho khoản thu không còn được đáp ứng; nghĩa vụ này khác với việc tái chấp nhận đơn.
- Khi kết quả hoàn chưa rõ, giữ hạn mức đang xử lý, không tạo thêm nghĩa vụ hoặc khoản hoàn độc lập mỗi lần hỏi lại.
- Khi hoàn thành công, tổng hoàn không vượt tiền thực thu liên quan; bản gửi lại và bản tin lặp không làm tăng tổng tiền.
- Màn hình nói rõ tình trạng thực, không báo “thanh toán thất bại” sau khi đã có tiền thu thành công.

Chính sách có thể cho phép đề nghị một lần mua mới với ngày giao hoặc hàng thay thế. Đề nghị không phải sự đồng ý của khách; không dùng tiền đang phải hoàn như sự chấp thuận ngầm cho đơn mới.

## 9. Ví dụ hoàn chỉnh: nghiệm thu hồ sơ O-2012 qua gián đoạn và hậu mãi

### 9.1. Phạm vi ca chính

Ca chính dùng dữ kiện ở mục 3. A có quyền truy cập đúng cửa hàng; giá và mã còn hiệu lực tại xác nhận `v7`. Nhóm kiểm thử tạo gián đoạn sau chấp nhận và sau thu, không tạo một khoản thu thứ hai. Ca kết thúc bằng trả một đèn để kiểm tra rằng phục hồi đặt hàng không làm mất lịch sử hậu mãi.

| Mốc | Bằng chứng phát sinh | Phản hồi hoặc hành động quan sát được |
| :--- | :--- | :--- |
| `E01` | Tiếp nhận `K-2012-A/v7`, dữ kiện được nhận diện | A thấy đang xử lý |
| `E02` | Giữ 2 đèn và 1 ấm, một quyền mã đã xác định | Chưa thông báo đơn thành công trước cửa chấp nhận |
| `E03` | Chấp nhận `O-2012`, tổng 930.000, mã dùng một lượt | Phản hồi tới khách bị mất có kiểm soát |
| `E04` | A gửi lại `K-2012-A/v7` hai lần | Cùng dẫn về `O-2012`, đang chờ thanh toán |
| `E05` | Một nghĩa vụ thu 930.000 được yêu cầu thực hiện | Kết quả lần thử chưa rõ; khách chưa được mời thu độc lập lần nữa |
| `E06` | Nguồn xác nhận `CH-2012-1` thu 930.000; thông tin tới bản chiếu đơn bị chậm | A hỏi lại vẫn không tạo đơn hoặc khoản thu mới |
| `E07` | Giao dịch nguồn được đối chiếu, ghi nhận một tác động thu | Đơn hiển thị đã thanh toán 930.000 |
| `E08` | Bản tin thành công cùng giao dịch được nhận lại | Tổng thu vẫn 930.000 |
| `E09` | Giao đủ ba đơn vị theo các chứng từ hợp lệ | Bản gửi lại đặt hàng chỉ tra kết quả, không tạo việc giao mới |
| `E10` | Nhận trả một đèn, duyệt quyền hoàn 270.000 | Tách quyền hoàn khỏi giao dịch hoàn |
| `E11` | `RF-2012-1` hoàn thành công 270.000; nhận lại kết quả | Tổng hoàn vẫn 270.000, thu ròng 660.000 |
| `E12` | A gửi lại lần xác nhận cũ | Thấy cùng đơn gốc và tình hình hậu mãi hiện tại trong phạm vi được phép |

### 9.2. Bộ đối chiếu cuối ca

| Phạm vi kiểm tra | Kết quả đạt | Bằng chứng cần truy được |
| :--- | :--- | :--- |
| Danh tính mua | Một kết luận chấp nhận cho `K-2012-A/v7` | Liên kết từ các lần truyền về quyết định E03 |
| Đơn | Đúng `O-2012`, tổng gốc 930.000 | Dòng, số lượng, giá và phân bổ lúc chấp nhận |
| Hàng trước giao | Một quyền giữ hiệu lực cho 2 đèn và 1 ấm | Nguồn giữ và chuyển quyền, không cộng lịch sử thành hiện tại |
| Hàng sau giao và trả | Giao lịch sử 3 đơn vị; nhận trả 1; khách giữ 2 | Dòng trả một đèn nối về lần giao thực tế |
| Ưu đãi | Một lượt `MA100` đã dùng cho đơn, không lặp theo E04/E12 | Lịch sử giữ/chuyển dùng; không khôi phục lượt khi trả một phần theo chính sách ca |
| Thu | Một khoản thu thành công 930.000 | `CH-2012-1`, phạm vi tài khoản và đơn liên quan |
| Hoàn | Một quyền hoàn 270.000, tổng hoàn thành công 270.000 | Quyết định trả và `RF-2012-1` nối về nguồn thu |
| Còn phải giao | 0 theo nghĩa vụ giao gốc sau giao đủ | Lịch sử giao không bị giảm vì nhận trả |
| Tiền ròng | 660.000 | 930.000 − 270.000 và 270.000 + 360.000 + 30.000 |
| Thông báo | Nội dung khớp bằng chứng, không tạo tác động hàng/tiền | Danh tính thông báo tách khỏi danh tính đơn và giao dịch |

Hàng trả có được nhập lại để bán hay phải cách ly là quyết định kho riêng. Ca này không dùng “khách trả một đèn” để mặc nhiên cộng ngay một đèn vào khả dụng bán.

### 9.3. Những lựa chọn thiết kế cần giải thích trong bàn giao

- **Tách kết quả gốc và tình hình hiện tại:** E12 vẫn chứng minh khách xác nhận 930.000, đồng thời cho biết đã hoàn 270.000. Nếu đổi tổng gốc thành 660.000, lịch sử xác nhận và thanh toán không còn khớp.
- **Kiểm tra sổ hiệu lực thay vì số dòng nhật ký:** nhiều lần truyền hoặc nhiều bản tin được lưu là bình thường. Chúng chỉ sai khi sinh thêm quyền giữ, dùng mã hoặc tiền ngoài nghĩa vụ.
- **Giữ nguồn giao dịch:** cùng số tiền 930.000 chưa đủ kết luận hai bản tin là cùng một khoản thu. Cần đối chiếu định danh giao dịch và phạm vi nguồn; hai giao dịch thật khác nhau phải được ghi nhận và xử lý thừa thu, không che bằng cách bỏ một dòng.
- **Không dùng đặt hàng lại làm phục hồi mọi bước:** gửi lại đặt chỉ tìm hoặc tiếp tục cùng lần mua. Hủy, thanh toán lại sau thất bại cuối và hoàn sau trả là các quyết định có điều kiện và danh tính riêng.
- **Tách đúng/sai của trạng thái khỏi lỗi hiển thị:** E06 cho thấy bản chiếu có thể chậm. Cần tiêu chí phục hồi và giới hạn hiển thị phù hợp, nhưng không để độ trễ che mất tiền thật hoặc cho phép thu thêm.

### 9.4. Nhánh lỗi cần phát hiện từ chính ca chính

Nếu sau E08 hệ thống hiển thị thu 1.860.000 nhưng nguồn chỉ có một giao dịch 930.000, đây là **đếm tác động hai lần**. Cần sửa bản ghi nhận hoặc bản tổng hợp theo bằng chứng, không phát lệnh hoàn 930.000 khi chưa có khoản tiền thật thừa.

Nếu nguồn thực sự có hai giao dịch thành công khác nhau, mỗi giao dịch 930.000, đây là **thừa thu thật**. Không được sửa màn hình về 930.000 rồi coi xong. Phải giữ cả hai giao dịch, xác định nghĩa vụ xử lý khoản thừa và đối chiếu kết quả hoàn hoặc giải pháp được cho phép.

Hai nhánh có thể có cùng con số sai trên màn hình nhưng đòi hỏi tác động nghiệp vụ khác nhau. Bộ nghiệm thu phải phân biệt, nếu không chính thao tác sửa lỗi có thể gây hoàn thiếu hoặc hoàn thừa.

## 10. Bằng chứng và kết thúc kiểm thử: đừng chỉ nhìn màn hình xanh

### 10.1. Năm chiều đối chiếu tối thiểu

Sau mỗi ca, thu được bằng chứng cho ít nhất năm chiều sau:

1. **Yêu cầu và quyết định:** khóa nào, nội dung nào, kết quả nào có hiệu lực; bản gửi lại nào là tương đương hoặc xung đột.
2. **Cam kết đơn:** đơn, phiên bản, dòng, lượng và tổng tiền; không nhầm hồ sơ chuẩn bị với chấp nhận.
3. **Nguồn lực:** giữ hàng và hạn mức ưu đãi đang hiệu lực, đã chuyển, đã dùng, đã nhả; lịch sử đủ giải thích nhưng không cộng trùng.
4. **Dòng tiền:** nghĩa vụ, lần thử, giao dịch nguồn, số thành công, đang xử lý và đã hoàn; đối chiếu đúng đơn vị tiền và phạm vi nguồn.
5. **Trình bày và ngoại lệ:** khách được thông tin gì, nhân viên xử lý gì, nghĩa vụ nào chưa kết thúc và ai chịu trách nhiệm.

Không nhất thiết nhóm BA phải đọc trực tiếp mọi bảng lưu trữ. Có thể sử dụng báo cáo thử nghiệm, bản xuất nghiệp vụ hoặc công cụ quan sát được kiểm soát. Nhưng mỗi số tổng phải dẫn được về chứng cứ, không chỉ là lời xác nhận “hệ thống đã chống trùng”.

### 10.2. Tiêu chí chờ có giới hạn

Không dùng quy tắc “đợi vài giây rồi thấy đúng là đạt” mà không có hợp đồng xử lý. Cần thỏa thuận:

- Khi nào phản hồi đang xử lý còn hợp lệ.
- Sự kiện hoặc điều kiện nào xác lập kết quả cuối.
- Khi nào cần chuyển từ tự phục hồi sang ngoại lệ.
- Trong thời gian chưa rõ, các quyền hàng, mã và hạn mức tiền được bảo vệ thế nào.
- Điều gì khách có thể làm mà không vô tình tạo nghĩa vụ mới.

Không tự đặt một thời hạn phổ quát cho mọi hệ thống. Cửa chờ phải dựa vào hành trình mua, cam kết phục hồi và bảo đảm của các bên liên quan. Thời hạn trong đặc tả kiểm thử phải đo được và có người xác nhận.

### 10.3. Không để bằng chứng kiểm thử làm lộ dữ liệu

Bản bàn giao thường chỉ cần mã giả lập, phần lượng, số tiền, trạng thái và liên kết giao dịch đã che phù hợp. Không đưa số thẻ đầy đủ, mã bảo mật, thông tin đăng nhập hoặc dữ liệu khách thật vào ảnh và bộ bằng chứng học tập.

Thử quyền truy cập bằng hai chủ thể độc lập. Khi B đoán được `K-2012-A`, kết quả an toàn không chỉ là không tạo trùng; B cũng không được nhận địa chỉ, mặt hàng hoặc tình trạng thanh toán của A. Đừng coi khóa chống trùng là bí mật xác thực duy nhất.

## 11. Bộ tiêu chí nghiệm thu dùng để chốt phạm vi

Các tiêu chí dưới đây phải được gắn vào những ca cụ thể, với tiền điều kiện và bằng chứng đã mô tả. Chúng không thay thế ma trận điểm gián đoạn.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| `AC01` | Cùng chủ thể, cửa hàng, khóa và bản xác nhận | Có nhiều lần truyền trước kết luận | Chỉ hình thành một kết luận nghiệp vụ cho lần mua, không nhân tác động theo số lần truyền |
| `AC02` | Giữ hàng đã có, phản hồi mất | Gửi lại tại P2 | Nhận diện quyền cũ; lượng giữ hiệu lực không vượt lượng đã xác nhận |
| `AC03` | Giữ mã đã có, phản hồi mất | Gửi lại trước chấp nhận | Không giữ lượt thứ hai hoặc tự từ chối vì tính quyền của mình hai lần |
| `AC04` | Đơn đã chấp nhận, phản hồi khách mất | Gửi lại cùng dữ kiện | Trả hoặc tra được cùng đơn, đúng bản giá; không tạo đơn mới |
| `AC05` | Cùng khóa đang gắn v7 | Gửi lại dữ kiện v8 có thay đổi ý nghĩa | Có kết quả xung đột rõ; không sửa đơn hoặc tạo lần mua mới ngầm |
| `AC06` | Lần thanh toán đang chưa rõ kết quả | Khách tìm lại kết quả | Không tự khởi tạo thêm lần thu độc lập; nghĩa vụ được bảo vệ và tiếp tục theo dõi |
| `AC07` | Lần thử thất bại cuối và chưa có tiền thu | Thực hiện lần thử thay thế được phép | Vẫn cùng đơn và nghĩa vụ; không dùng thêm ưu đãi hoặc giữ lại hàng lần nữa |
| `AC08` | Một giao dịch nguồn thành công | Nhận bản tin lặp với mã thông báo mới | Tác động thu chỉ được tính một lần theo giao dịch thật và phạm vi nguồn |
| `AC09` | Hai giao dịch thật cùng thu thành công | Đối chiếu phát hiện thừa thu | Không bỏ một giao dịch để ép số; có nghĩa vụ xử lý tiền thừa và bằng chứng kết thúc |
| `AC10` | A và B tranh hàng cuối | Gửi lại đồng thời nhiều lần | Tổng quyền hiệu lực không vượt tồn; kết quả thắng có căn cứ, không phụ thuộc số lần bấm |
| `AC11` | Chưa chấp nhận và có quyết định từ chối cuối | Gửi lại trong lúc bù chưa rõ | Không mở lại mua; quyền bù và ngoại lệ vẫn được theo dõi tới kết luận |
| `AC12` | Đơn hết hạn hợp lệ, hàng đã cấp người khác | Thu cũ đến muộn | Ghi tiền thật, không phục hồi tồn cũ, xử lý nghĩa vụ hoàn theo chính sách |
| `AC13` | Đã ghi nhận thu nhưng gửi thông báo lỗi | Hệ thống phục hồi hoặc khách hỏi lại | Chỉ xử lý thông báo, không tạo đơn/thu/giữ mới |
| `AC14` | Đơn giao đủ và hoàn một đèn thành công | Phát lại lần xác nhận cũ | Giữ tổng gốc 930.000, hoàn 270.000, thu ròng 660.000; không giao hoặc hoàn lại |
| `AC15` | B không có quyền với đơn A | B dùng khóa của A | Không lộ dữ liệu và không tác động đơn; giữ dấu vết kiểm tra phù hợp |
| `AC16` | Hết cửa phản hồi đầy đủ nhưng còn dấu vết quyết định | Khách gửi lại | Không tự tạo mới do thiếu bản phản hồi; có đường tra cứu hoặc xử lý rõ ràng |
| `AC17` | Bản chiếu đang chậm so với giao dịch nguồn | Quan sát kết quả phục hồi | Phản hồi không khẳng định sai tiền; tới cửa kết thúc phải đối chiếu đủ hoặc mở ngoại lệ |
| `AC18` | Một ca đã kết thúc | Bắt đầu ca gián đoạn độc lập khác | Khởi tạo đúng dữ kiện hoặc ghi rõ tiếp nối; không lấy tồn/mã đã tiêu dùng của ca trước làm đầu vào ngầm |

## Lỗi thường gặp và cách sửa

| Cách kiểm tra sai | Hệ quả bị bỏ sót | Cách sửa |
| :--- | :--- | :--- |
| Chỉ đếm một đơn | Kho giữ hai lần, mã dùng hai lượt, tiền thu hai khoản vẫn lọt | Đối chiếu riêng đơn, hàng, mã, nghĩa vụ và giao dịch tiền |
| Ngắt kết nối trước tác động nhưng báo đã kiểm tra mất phản hồi sau tác động | Không thử được vùng dễ tạo trùng nhất | Ghi chính xác tác động nào đã có bằng chứng và xác nhận nào bị mất |
| Cho rằng giao diện báo lỗi nghĩa là chưa tạo | Khách được hướng dẫn mua lại và tạo hai cam kết | Tra cùng danh tính xác nhận, phân biệt chưa tới, đang xử lý và đã chấp nhận |
| Luôn đổi khóa trong ca gửi lại | Thực chất đang kiểm tra mua mới | Giữ nguyên khóa và bản xác nhận; thêm ca khóa mới riêng |
| Luôn gửi lại sau khi nhánh đầu đã kết thúc | Bỏ sót cạnh tranh khi đang giữ hoặc chấp nhận | Thêm bản gửi lại trong lúc nhánh cũ chưa rõ kết quả |
| Kiểm tra tồn bằng số tồn vật lý | Giữ thừa không làm giảm tồn vật lý nên không bị phát hiện | Kiểm tra quyền giữ hiệu lực và khả dụng dành bán bên cạnh tồn vật lý |
| Cộng mọi bản ghi lịch sử giữ mã | Có thể kết luận sai là trùng dù chỉ chuyển quyền hợp lệ | Phân biệt lịch sử, giữ hiệu lực và đã dùng, bảo toàn hạn mức tại mỗi mốc |
| Đếm thông báo tiền thay vì giao dịch thật | Một khoản bị tính nhiều lần hoặc hai khoản thật bị gộp | Dùng định danh giao dịch và phạm vi nguồn, rồi đối chiếu nghĩa vụ |
| Báo hoàn thừa thu chỉ từ số tổng sai trên màn hình | Có thể phát lệnh hoàn khi tiền thật chưa thừa | Phân biệt lỗi ghi nhận với thừa thu thật trước khi tác động tiền |
| Coi mọi trạng thái đang xử lý là đạt vô thời hạn | Nghĩa vụ kẹt nhưng không ai chịu trách nhiệm | Có cửa kết thúc, cơ chế đối soát và ngoại lệ cụ thể |
| Dùng gửi lại tạo đơn để sửa thông báo, thanh toán hoặc hủy | Một lệnh làm nhiều tác động không kiểm soát | Tách danh tính và điều kiện của từng nghiệp vụ phục hồi |
| Chỉ thử chủ thể đúng | Bảo vệ chống trùng đạt nhưng lộ đơn khi đoán khóa | Thêm ca quyền truy cập và phạm vi cửa hàng, không coi khóa là xác thực |

## Bài thực hành

Mỗi bài sau độc lập với O-2012 và với các bài khác. Không mang tồn, lượt mã hoặc số tiền từ ca chính sang nếu đề không nêu.

### Bài 1. Mất phản hồi sau giữ hàng

Một lần xác nhận `K-A` muốn hai hộp, mỗi hộp 180.000 đồng, không ưu đãi, phí giao 20.000. Kho có đúng hai hộp. Hệ thống đã giữ đủ hai hộp cho `K-A`, nhưng phản hồi giữ bị mất trước khi có quyết định chấp nhận. Hai bản cùng khóa/cùng nội dung đến trong lúc đang xác định kết quả.

Yêu cầu bàn giao:

1. Nêu trạng thái nghiệp vụ đã biết và điều chưa được phép báo khách.
2. Viết một tiêu chí nghiệm thu cho lượng giữ và một tiêu chí cho kết quả tạo đơn.
3. Xác định tổng phải trả nếu lần mua được chấp nhận và số tiền đã thu trước khi có bước thanh toán.
4. Giải thích vì sao “không còn hộp khả dụng” chưa chứng minh lần mua của khách phải bị từ chối.

<details>
<summary>Tự đối chiếu bài 1</summary>

Giữ hàng đã có bằng chứng, nhưng chưa có cam kết chấp nhận. Không báo đã tạo đơn thành công chỉ từ quyền giữ. Phản hồi tạm có thể nói đang xác minh, đồng thời bảo vệ cùng lần mua khỏi tác động thừa.

Một tiêu chí về hàng: cho trước đã giữ hai hộp cho `K-A`, khi nhận thêm hai bản tương đương trong lúc chưa rõ phản hồi, thì tổng lượng giữ hiệu lực của lần mua vẫn hai và không có quyền độc lập mới. Một tiêu chí về đơn: khi điều kiện còn lại đạt và cửa chấp nhận kết thúc, có đúng một quyết định chấp nhận dẫn về cùng một đơn; nếu không đạt phải có kết luận cùng việc giải phóng hoặc ngoại lệ rõ.

Tổng khi chấp nhận là 2 × 180.000 + 20.000 = 380.000 đồng. Chưa có giao dịch thu thì đã thu bằng 0, dù hàng đã được giữ.

Khả dụng bằng 0 có thể chính vì hai hộp đang được giữ cho `K-A`. Phải xác minh chủ sở hữu, lượng và hiệu lực của quyền trước khi kiểm tra điều kiện tiếp tục; coi quyền của mình là hàng bị người khác lấy sẽ từ chối sai và có thể làm kẹt nguồn lực.

</details>

### Bài 2. Một khoản thu, hai thông báo và một màn hình sai

Đơn `O-B` có nghĩa vụ 640.000 đồng. Nguồn thanh toán xác nhận duy nhất giao dịch `CH-B1` thu 640.000. Hai bản tin có mã gửi khác nhau cùng nói về `CH-B1`. Sau phục hồi, màn hình hiển thị đã thu 1.280.000. Không có giao dịch thật khác trong phạm vi nguồn được đối chiếu.

Yêu cầu:

1. Phân loại lỗi và nêu số tiền thật phải giữ trong sổ thu.
2. Có được lập lệnh hoàn 640.000 ngay để màn hình còn đúng tổng không?
3. Viết tiêu chí nghiệm thu cho lần nhận lại thông báo lần thứ ba.
4. Thay dữ kiện: nếu có thêm `CH-B2` khác biệt, cũng thành công 640.000, phương án nghiệp vụ phải đổi thế nào?

<details>
<summary>Tự đối chiếu bài 2</summary>

Với dữ kiện đầu, đây là ghi nhận hoặc tổng hợp trùng tác động của một giao dịch. Tiền thật đã thu là 640.000; phải giữ lịch sử hai lần nhận thông báo nhưng chỉ một tác động thu của `CH-B1` trong đúng phạm vi nguồn.

Không lập hoàn chỉ để cân màn hình: không có khoản thật thừa 640.000. Hoàn lúc này sẽ trả bớt tiền hợp lệ và tạo thiếu thu. Cần sửa bản ghi nhận hoặc bản tổng hợp theo bằng chứng, giữ dấu vết điều chỉnh.

Tiêu chí mẫu: cho trước `CH-B1` đã được ghi nhận 640.000, khi nhận bản tin thứ ba cùng giao dịch dù mã gửi khác, thì tổng thu vẫn 640.000, còn phải trả 0, không tạo khoản hoàn và không tạo lại đơn hoặc quyền hàng.

Nếu `CH-B2` là một giao dịch thật khác, tổng tiền thật là 1.280.000 trong khi nghĩa vụ chỉ 640.000. Cần ghi đủ hai giao dịch và xác lập cách giải quyết 640.000 thừa theo chính sách. Không gộp bỏ `CH-B2` với `CH-B1`; nếu hoàn, phải liên kết khoản thừa, nguồn và kết quả hoàn để không hoàn trùng khi khách hỏi lại.

</details>

### Bài 3. Cùng khóa, giỏ đổi và lời mời mua thêm

A xác nhận `K-C/v3`: ba bình, đơn giá 150.000, giảm toàn đơn 45.000 phân bổ đều, giao 15.000. Đơn `O-C` đã được chấp nhận nhưng phản hồi mất. A sửa giỏ còn hai bình và gửi `K-C/v4`. Sau đó A nói rõ muốn giữ O-C và mua thêm hai bình theo giá hiện tại, không dùng mã. Giá hiện tại là 160.000 mỗi bình, phí giao lần mua thêm là 15.000.

Yêu cầu:

1. Tính tổng đã chấp nhận của O-C.
2. Nêu kết quả đúng cho bản `K-C/v4`, trước khi có lời xác nhận mua thêm.
3. Xác định danh tính và tổng tiền của lần mua thêm hợp lệ.
4. Sau khi hai đơn đều thu đủ, nếu O-C hoàn một bình theo phân bổ gốc và không hoàn phí, tính tổng thu ròng. Nêu điều bản gửi lại `K-C/v3` không được làm.

<details>
<summary>Tự đối chiếu bài 3</summary>

O-C có tiền hàng 450.000 − 45.000 = 405.000; cộng phí 15.000 thành 420.000. Mỗi bình thực trả 135.000.

`K-C/v4` đổi số lượng có ý nghĩa nên là xung đột với bản đã gắn khóa. Không sửa O-C thành hai bình, không tự cấp khóa mới để tạo thêm đơn và không trình bày O-C như thể đã đáp ứng v4.

Khi khách xác nhận mua thêm rõ ràng, đó là một lần mua mới với danh tính mới, kiểm tra lại hàng và điều kiện hiện tại. Tổng lần mới là 2 × 160.000 + 15.000 = 335.000, không kế thừa tự động mã của O-C.

Hai khoản thu tổng là 420.000 + 335.000 = 755.000. Hoàn một bình của O-C là 135.000, nên thu ròng toàn bộ là 620.000. Đối chiếu: O-C còn hai bình 270.000 và phí 15.000 thành 285.000; cộng đơn mới 335.000 bằng 620.000.

Bản phát lại `K-C/v3` chỉ tìm hoặc trả kết quả O-C và tình hình hiện tại trong phạm vi được phép. Nó không tạo lần mua thêm, không hoàn lại bình và không xét lại tiền hoàn bằng giá hiện tại 160.000.

</details>

### Bài 4. Bàn giao ba ca gián đoạn không được nhập làm một

Một cửa hàng chấp nhận đơn chờ thanh toán sau khi giữ đủ hàng và mã. Mỗi ca độc lập có một sản phẩm giá 500.000, mã giảm 50.000, phí giao 20.000; tổng đã xác nhận 470.000. Chỉ còn một sản phẩm và một lượt mã.

- **Ca D1:** Hàng đã giữ; chưa rõ kết quả giữ mã; chưa có quyết định chấp nhận. Hai bản cùng khóa/cùng nội dung đến.
- **Ca D2:** Đơn đã chấp nhận, nguồn thu thành công 470.000, màn hình còn chờ. Khách gửi lại lần xác nhận và cùng bản tin thu được giao lại.
- **Ca D3:** Đơn đã hết hạn theo quyết định có hiệu lực; hàng và mã đã được cấp hợp lệ cho B. Sau đó phát hiện giao dịch cũ của A thu thành công 470.000. Chính sách ca yêu cầu hoàn toàn bộ khoản thu không được đáp ứng; không bán thay thế nếu A chưa đồng ý.

Hãy bàn giao bảng cho mỗi ca gồm: kết quả phản hồi, quyền hàng, quyền mã, thu thật, nghĩa vụ hoàn nếu có và điều kiện kết thúc. Viết ba tiêu chí Given–When–Then: một cho D1, một cho D2, một cho D3. Phân biệt kết quả tạm với kết quả cuối và không lấy hàng của B để làm phép đối chiếu cho A.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Ca | Kết quả và hàng/mã | Thu và hoàn | Kết thúc đạt |
| :--- | :--- | :--- | :--- |
| D1 | Cùng lần mua đang xác minh; không giữ thêm hàng hoặc mã; chưa được báo đơn chấp nhận khi thiếu kết quả bắt buộc | Chưa có bằng chứng thu nên chưa ghi thu; không tạo nghĩa vụ hoàn giả | Đủ điều kiện thì chấp nhận đúng một đơn với tổng 470.000; không đủ thì từ chối có căn cứ và giải phóng/ngoại lệ quyền chuẩn bị |
| D2 | Trả cùng đơn; hàng và mã không tăng tác động theo lần gửi lại | Một giao dịch thu 470.000, không phải 940.000; không hoàn nếu không có tiền thừa hoặc quyền hoàn khác | Trạng thái tiền được đối chiếu đúng, còn phải trả 0, không tác động mua lặp |
| D3 | Không hồi sinh đơn hoặc lấy hàng/mã của B; A vẫn có lịch sử đơn đã hết hạn | Ghi thu thật 470.000, lập một nghĩa vụ hoàn 470.000; khi chờ, bảo vệ hạn mức; khi thành công, thu ròng 0 | Có bằng chứng hoàn đủ hoặc ngoại lệ đang được quản lý; chỉ ghi kết thúc hoàn khi có kết quả thành công, không dùng mất phản hồi làm kết luận |

Tiêu chí D1: cho trước giữ hàng của A đã hiệu lực và quyền mã chưa rõ, khi hai bản tương đương đến, thì không tạo thêm quyền chuẩn bị; chỉ chốt chấp nhận sau khi xác minh đủ điều kiện, hoặc kết thúc từ chối/bù theo hợp đồng. Phản hồi tạm phải nói đúng điều còn chưa rõ.

Tiêu chí D2: cho trước nguồn đã thu 470.000 và bản chiếu còn chờ, khi nhận lại lần xác nhận cùng bản tin giao dịch, thì đối chiếu một khoản thu 470.000 cho cùng đơn, không thu lại, không dùng mã hoặc giữ hàng lần nữa.

Tiêu chí D3: cho trước quyền hàng/mã của B hợp lệ sau hết hạn đơn A, khi xác nhận thu muộn của A, thì không thay quyền của B; ghi giao dịch thật và một nghĩa vụ hoàn của A. Bản tin thu/hoàn hoặc yêu cầu hỏi lại lặp không làm tổng hoàn vượt 470.000. Nếu hoàn chưa rõ, hệ thống không tuyên bố A đã nhận tiền và không tạo nghĩa vụ hoàn mới để thử tiếp.

Ba ca là độc lập. Không cộng thu của D2 và D3 thành 940.000 cho một đơn hoặc dùng quyền giữ của D1 như thể còn tồn tại trong D3.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mất phản hồi ở trình duyệt chưa đủ để phân loại một ca vào P0?
2. Tại sao phải thử cả trước tác động và sau tác động nhưng trước xác nhận của cùng một bước giữ hàng?
3. Cùng khóa lần lượt trả “đang xử lý”, “đã chấp nhận” và “đã thanh toán” có nhất thiết vi phạm nhất quán không?
4. Hai mã thông báo khác nhau và hai mã giao dịch thu khác nhau dẫn đến cách đối chiếu khác nhau thế nào?
5. Vì sao quyền giữ hàng có nhiều dòng lịch sử không tự chứng minh đã giữ trùng?
6. Khi hết cửa lấy phản hồi đầy đủ, điều gì ngăn hệ thống mặc nhiên coi bản gửi lại là lần mua mới?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Khách chỉ biết không nhận được câu trả lời, không biết yêu cầu đã đến hay quyết định đã được chốt. P0 cần bằng chứng chưa tiếp nhận trong thử nghiệm có kiểm soát; vận hành phải tìm lại cùng danh tính trước khi kết luận.
2. Trước tác động thử việc tiếp tục khi chưa giữ, còn sau tác động thử việc nhận diện quyền đã có. Chỉ thử phía trước sẽ không phát hiện lần gọi lại tạo thêm giữ vì bên gọi chưa nhận xác nhận.
3. Không nhất thiết. Kết quả gốc phải vẫn gắn cùng lần mua, đơn và bản giá; tình hình hiện tại được tiến lên theo bằng chứng. Phải phân biệt tiến triển hợp lệ với thay đổi quyết định gốc hoặc ghép các trường từ những phiên bản không đồng nhất.
4. Mã thông báo khác có thể chỉ là hai lần giao tin về một giao dịch, nên tác động tiền chỉ tính một lần. Hai giao dịch thật khác nhau phải được ghi đủ; nếu tổng vượt nghĩa vụ thì xử lý thừa thu, không gộp bỏ giao dịch để làm đẹp số tổng.
5. Lịch sử có thể ghi chuyển quyền từ chuẩn bị sang đơn hoặc nhiều lần xác minh. Cần cộng đúng quyền đang hiệu lực theo chủ sở hữu, phần lượng và phạm vi; cộng tất cả dòng lịch sử có thể tạo kết luận trùng giả.
6. Dấu vết danh tính, dữ kiện và quyết định còn được giữ theo chính sách giúp nhận ra lần mua cũ, hoặc chuyển tra cứu có trách nhiệm. Hết bản phản hồi không phải xác nhận ý định mới; nếu chưa đủ bằng chứng thì báo giới hạn và bảo vệ nghĩa vụ, không tự tạo lại.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ca ghi rõ chủ thể, cửa hàng, khóa, bản xác nhận và dữ kiện độc lập hay tiếp nối.
- [ ] Mỗi điểm gián đoạn chỉ rõ tác động đã có bằng chứng và xác nhận nào bị mất.
- [ ] Đã có ca trước và sau tác động giữ hàng, giữ mã, chấp nhận đơn và ghi nhận thu.
- [ ] Bản gửi lại tương đương không nhân cam kết đơn, quyền hàng hoặc lượt mã đang hiệu lực.
- [ ] Cùng khóa đổi lượng, phí hoặc điều kiện ưu đãi có kết quả xung đột, không sửa đơn cũ ngầm.
- [ ] Ca cạnh tranh hàng/mã cuối đối chiếu tổng quyền hiệu lực và căn cứ thắng, không suy từ số lần bấm.
- [ ] Giao dịch đang chưa rõ không bị coi là thất bại cuối hoặc cho phép thu độc lập thiếu kiểm tra.
- [ ] Phân biệt một giao dịch nhận nhiều thông báo với hai khoản thu thật, và không hoàn chỉ để sửa số hiển thị.
- [ ] Đối chiếu được O-2012: thu 930.000, hoàn một đèn 270.000, thu ròng 660.000 theo phân bổ gốc.
- [ ] Thu muộn sau hết hạn không lấy quyền của người thắng mới; nghĩa vụ hoàn có nguồn và giới hạn rõ.
- [ ] Kết quả tạm có cửa kết thúc hoặc ngoại lệ có trách nhiệm, không dùng “đang xử lý” để bỏ nghiệm thu.
- [ ] Ca sai chủ thể không lộ đơn; bộ bằng chứng không chứa dữ liệu thanh toán hoặc khách thật ngoài nhu cầu.

## 12. Bản bàn giao cuối: từ điểm mất phản hồi đến kết quả có thể chứng minh

Một bộ nghiệm thu có thể được chốt ngắn gọn bằng sáu đầu ra:

1. Hợp đồng xác định một lần xác nhận mua, dữ kiện tương đương và trường hợp xung đột.
2. Sơ đồ hoặc bảng hành trình chỉ rõ cửa chấp nhận, quyền hàng/mã và các bước tiền; không nhầm màn hình với ranh giới cam kết.
3. Ma trận điểm gián đoạn có cả trước tác động và sau tác động nhưng mất xác nhận.
4. Bộ ca gửi lại trong khi đang xử lý, cùng khóa đổi dữ kiện, mua thêm thật, tranh hàng cuối, hết hạn và thu muộn.
5. Bằng chứng đối chiếu riêng đơn, hàng, ưu đãi, tiền và ngoại lệ, với số liệu cuối có thể tính lại.
6. Tiêu chí kết thúc hoặc chuyển xử lý có trách nhiệm cho kết quả chưa rõ; không để “đang xử lý” trở thành cách tránh nghiệm thu.

Đối với O-2012, câu kết luận đạt không chỉ là “có một đơn”. Nó phải chứng minh đúng một cam kết 930.000 cho lần xác nhận, đúng quyền hàng và mã, một khoản thu 930.000, một quyền hoàn một đèn 270.000 sau giao và thu ròng 660.000. Từng bản gửi lại có thể được lưu để truy vết, nhưng không bản nào được tạo thêm cam kết, hàng hoặc tiền ngoài điều kiện đã xác lập.

Giá trị của ma trận gián đoạn là giúp nhóm dự án biết hệ thống đang phục hồi **sự thật nào**, không chỉ chạy lại **lệnh nào**. Khi câu trả lời đó rõ ở từng điểm, người mua có thể tìm lại giao dịch mà không phải gánh rủi ro mua trùng, còn vận hành có đủ bằng chứng giải quyết những phần chưa thể tự kết thúc.

## Tài liệu tham khảo

1. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra sự ràng buộc giữa khóa, dữ kiện và việc gửi lại; phân biệt hợp đồng API theo phiên bản với hợp đồng lần mua của cửa hàng. Không lấy thời hạn lưu khóa của một nhà cung cấp làm thời hạn phổ quát.
2. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra thông báo lặp và thứ tự tiếp nhận để chọn ca kiểm chứng nguồn thu; không đồng nhất một bản tin với một giao dịch tiền mới.
3. [Amazon Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra cách phân biệt bản gửi lại với ý định khác và trường hợp yêu cầu đến muộn; dùng để đặt câu hỏi nghiệm thu, không thay chính sách hàng, mã hoặc hoàn tiền của ca.
