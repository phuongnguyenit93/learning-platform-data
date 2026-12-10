# Shrinking để tìm trường hợp phản chứng nhỏ

## Mục tiêu học tập

Sau bài học, bạn có thể giải thích vai trò của shrinking trong kiểm thử dựa thuộc tính (Property-Based Testing – PBT); phân biệt dữ liệu gây lỗi ban đầu với trường hợp phản chứng đã được rút gọn; đọc quá trình shrink để hiểu lỗi; chọn chiến lược rút gọn phù hợp với số, chuỗi, danh sách, cấu trúc lồng nhau và chuỗi thao tác; giữ nguyên các ràng buộc nghiệp vụ trong khi thu nhỏ dữ liệu; và lưu đủ thông tin để tái hiện lỗi sau khi kiểm thử kết thúc.

## 1. Shrinking là gì?

Kiểm thử dựa thuộc tính tạo nhiều đầu vào từ một miền dữ liệu rồi kiểm tra xem một thuộc tính (property) có luôn đúng hay không. Thay vì chỉ viết một số ví dụ cố định, người kiểm thử mô tả quy luật cần đúng, chẳng hạn:

- Sắp xếp một danh sách không làm thay đổi số lượng phần tử.
- Đảo một danh sách hai lần phải trả lại danh sách ban đầu.
- Mã hóa rồi giải mã dữ liệu phải khôi phục dữ liệu gốc.
- Tổng các phần tử của hai danh sách nối lại phải bằng tổng của từng danh sách cộng với nhau.
- Một giao dịch bị từ chối không được làm thay đổi số dư.

PBT có thể tìm được một đầu vào khiến thuộc tính sai. Đầu vào đó được gọi là **counterexample (trường hợp phản chứng)**. Tuy nhiên, dữ liệu được sinh ban đầu có thể dài, nhiều trường hoặc chứa những giá trị khó hiểu. Một danh sách vài chục phần tử, một cây lồng nhiều tầng hoặc một chuỗi thao tác dài thường làm việc tìm nguyên nhân khó hơn.

**Shrinking** là quá trình thử rút gọn đầu vào đang làm thuộc tính thất bại, đồng thời kiểm tra rằng đầu vào rút gọn vẫn làm cùng thuộc tính thất bại. Mục tiêu là tìm một phản chứng nhỏ và dễ hiểu hơn để người phát triển nhanh chóng nhận ra điều kiện gây lỗi.

Ví dụ, một test sinh ra danh sách [17, -4, 8, 2] và phát hiện hàm đảo danh sách làm mất phần tử. Shrinker có thể lần lượt loại bỏ phần tử, giảm độ lớn của số và tiếp tục kiểm tra. Nếu [0] vẫn làm thuộc tính thất bại, đây là phản chứng dễ phân tích hơn danh sách ban đầu.

Shrinking là một phần quan trọng của vòng lặp PBT:

1. Sinh đầu vào.
2. Thực thi thuộc tính.
3. Nếu thuộc tính đúng, tiếp tục với đầu vào khác.
4. Nếu thuộc tính sai, giữ đầu vào làm phản chứng ban đầu.
5. Thử các biến thể đơn giản hơn.
6. Chỉ chấp nhận một biến thể khi nó vẫn tái hiện điều kiện thất bại cần điều tra.
7. Tiếp tục cho tới khi không còn phép rút gọn phù hợp hoặc đã đạt giới hạn.
8. Báo cáo phản chứng cuối cùng cùng thông tin tái hiện.

Shrinking không thay thế việc xác định expected result. Nó chỉ giúp thu nhỏ dữ liệu làm lộ ra sai lệch so với thuộc tính đã định nghĩa.

## 2. Vì sao cần phản chứng nhỏ?

Một phản chứng nhỏ thường giúp tiết kiệm thời gian điều tra vì nó giảm số yếu tố phải xem xét. Người phát triển có thể tập trung vào quy tắc hoặc thao tác tối thiểu làm hệ thống sai.

Phản chứng nhỏ có các lợi ích sau:

- **Dễ đọc:** ít phần tử, ít trường hoặc ít thao tác hơn.
- **Dễ tái hiện:** dữ liệu ngắn hơn, ít phụ thuộc hơn.
- **Dễ xác định nguyên nhân:** có thể nhìn thấy điều kiện tối thiểu làm lỗi xuất hiện.
- **Dễ chuyển thành regression test:** phản chứng có thể trở thành một ví dụ cố định trong bộ test.
- **Dễ trao đổi:** nhóm QA, developer và chủ sở hữu nghiệp vụ có thể thảo luận trên một trường hợp cụ thể.
- **Dễ phân biệt lỗi chính với dữ liệu nhiễu:** những phần không cần thiết được loại bỏ.

Ví dụ, một giao dịch lỗi được phát hiện sau 18 thao tác có thể khó hiểu. Nếu shrinking cho thấy chỉ cần tạo đơn, gửi callback thanh toán hai lần và kiểm tra số lần ghi nhận là đủ để tái hiện, nhóm có thể tập trung vào tính idempotent của callback.

Không phải lúc nào phản chứng ngắn nhất cũng là phản chứng hữu ích nhất. Một chuỗi thao tác ngắn nhưng không thể xảy ra trong sản phẩm thực tế không giúp điều tra. Một số trường hợp cần giữ lại ngữ cảnh nghiệp vụ, chẳng hạn trạng thái tài khoản hoặc quan hệ giữa các bản ghi. Mục tiêu là phản chứng nhỏ nhất trong phạm vi dữ liệu hợp lệ và phép rút gọn có ý nghĩa.

## 3. Phân biệt generation, failure và shrinking

Ba bước này có vai trò khác nhau:

| Hoạt động | Câu hỏi trả lời | Kết quả |
|---|---|---|
| Generation (sinh dữ liệu) | Những đầu vào nào cần được thử? | Một đầu vào được tạo từ chiến lược sinh. |
| Property evaluation (đánh giá thuộc tính) | Đầu vào có làm thuộc tính sai không? | Pass hoặc một dạng failure có thể quan sát. |
| Shrinking (rút gọn) | Có đầu vào đơn giản hơn vẫn làm thuộc tính sai không? | Một phản chứng nhỏ hơn cùng thông tin tái hiện. |

Ví dụ, generator tạo một danh sách 20 số. Thuộc tính kiểm tra phép đảo hai lần thất bại. Shrinker sau đó thử danh sách ngắn hơn và các số đơn giản hơn. Generator quyết định miền dữ liệu được khám phá; shrinker quyết định cách thu nhỏ phản chứng sau khi lỗi đã xuất hiện.

Không nên nhầm shrinking với việc chỉ lấy một phần dữ liệu sau khi test thất bại. Cắt danh sách một cách tùy ý có thể làm lỗi biến mất hoặc tạo ra một lỗi khác. Shrinker phải đánh giá lại thuộc tính trên từng ứng viên và giữ lại những ứng viên vẫn tái hiện failure theo tiêu chí đã chọn.

### 3.1. Thế nào là một failure cần giữ lại?

Trong PBT, failure có thể là:

- Assertion của thuộc tính không đúng.
- Hàm ném ngoại lệ ngoài hợp đồng.
- Kết quả không thỏa invariant.
- Hệ thống không kết thúc trong thời hạn được quy định.
- Một thao tác tạo tác động phụ không được phép.
- Trạng thái sau chuỗi thao tác không hợp lệ.

Trước khi shrinking, cần xác định **failure predicate** (điều kiện xác định một ứng viên vẫn thất bại). Nếu mục tiêu là điều tra lỗi tính toán, không nên chấp nhận một ứng viên chỉ vì nó làm test thất bại do timeout môi trường hoặc lỗi fixture không liên quan.

Khi có nhiều loại lỗi, hãy cân nhắc giữ cùng loại lỗi hoặc cùng dấu hiệu lỗi. Ví dụ, nếu đầu vào ban đầu làm assertion về số dư thất bại, một ứng viên chỉ làm test timeout không nhất thiết là phản chứng tương đương cho lỗi số dư đó.

## 4. Shrinking hoạt động như thế nào?

Một shrinker nhận đầu vào đang thất bại và đề xuất các đầu vào đơn giản hơn. Hệ thống thực thi lại thuộc tính trên từng ứng viên. Nếu ứng viên vẫn thất bại theo tiêu chí đang theo dõi, shrinker có thể tiếp tục rút gọn từ ứng viên đó. Nếu ứng viên không còn thất bại, nó bị loại và quá trình thử một hướng khác.

Quá trình khái quát:

~~~text
Phản chứng ban đầu
       |
       v
Sinh ứng viên đơn giản hơn
       |
       v
Chạy lại thuộc tính
       |
       +---- Thuộc tính vẫn thất bại? ---- Có ----> Giữ ứng viên
       |                                         |
       |                                         v
       |                                  Tiếp tục shrinking
       |
       +---- Không ------------------------------> Bỏ ứng viên
                                                  |
                                                  v
                                           Thử ứng viên khác
       |
       v
Không còn phép rút gọn phù hợp / đạt giới hạn
       |
       v
Báo cáo phản chứng cuối cùng
~~~

Một shrinker có thể thử nhiều dạng đơn giản hóa theo thứ tự ưu tiên. Với danh sách, nó có thể thử xóa một đoạn lớn trước, sau đó xóa các đoạn nhỏ, rồi đơn giản hóa từng phần tử. Với một đối tượng lồng nhau, nó có thể bỏ một nhánh con, bỏ trường tùy chọn hoặc thay giá trị bằng dạng đơn giản hơn.

### 4.1. Rút gọn cấu trúc trước hay giá trị trước?

Không có một thứ tự duy nhất phù hợp với mọi kiểu dữ liệu. Với danh sách hoặc chuỗi, giảm kích thước thường đem lại phản chứng dễ đọc. Với số, giảm độ lớn có thể nhanh chóng tìm ra giá trị nhỏ. Với cấu trúc phụ thuộc nhau, phải rút gọn theo nhóm để giữ tính hợp lệ.

Một chiến lược thường dùng là:

1. Thử giảm kích thước tổng thể.
2. Thử loại bỏ thành phần hoặc trường không cần thiết.
3. Thử đơn giản hóa các giá trị còn lại.
4. Thử thay các giá trị bằng đại diện đơn giản hơn trong cùng lớp.
5. Kiểm tra lại các ràng buộc và thuộc tính sau mỗi thay đổi.

Một số công cụ đan xen các loại phép rút gọn thay vì thực hiện đúng thứ tự trên. Hãy xem hành vi của công cụ đang sử dụng, đặc biệt khi cần giải thích shrink trace.

### 4.2. Shrink tree và các ứng viên

Có thể hình dung quá trình shrinking như một cây ứng viên. Nút gốc là phản chứng ban đầu; mỗi nút con là một phiên bản đơn giản hơn. Chỉ những nhánh vẫn làm thuộc tính thất bại mới được tiếp tục mở rộng.

Ví dụ với danh sách:

~~~text
[17, -4, 8, 2]
       |
       +--> [-4, 8, 2]
       |        |
       |        +--> [8, 2]
       |        |       |
       |        |       +--> [2]
       |        |
       |        +--> [-4]
       |
       +--> [17, 8, 2]
       |
       +--> [17, -4]
       |
       +--> [0, -4, 8, 2]
~~~

Sơ đồ chỉ minh họa các ứng viên có thể được thử, không phải thứ tự hoặc cây thực tế của một thư viện cụ thể. Ứng viên nào được giữ phụ thuộc vào việc thuộc tính còn thất bại hay không. Một ứng viên pass sẽ không được dùng làm gốc cho bước rút gọn tiếp theo trong nhánh đó.

## 5. Ví dụ thực hành: tìm lỗi trong hàm đảo danh sách

Giả sử hợp đồng của hàm đảo danh sách quy định rằng đảo danh sách hai lần phải trả lại đúng danh sách ban đầu. Thuộc tính cần kiểm tra là:

\[
reverse(reverse(xs)) = xs
\]

Một phiên bản triển khai có lỗi bỏ mất phần tử cuối trước khi đảo:

~~~python
def buggy_reverse(values):
    return list(reversed(values[:-1]))
~~~

Có thể mô tả test dựa thuộc tính bằng Hypothesis như sau:

~~~python
from hypothesis import given, strategies as st

@given(st.lists(st.integers()))
def test_reverse_is_involution(values):
    assert buggy_reverse(buggy_reverse(values)) == values
~~~

Generator có thể tạo ra danh sách dài và nhiều giá trị khác nhau. Với một đầu vào không rỗng, hàm lỗi loại phần tử cuối ở lần gọi đầu tiên. Lần gọi thứ hai không thể khôi phục phần tử đã mất, vì vậy thuộc tính thất bại.

Giả sử một phản chứng ban đầu là:

~~~text
[17, -4, 8, 2]
~~~

Shrinker có thể thử bỏ các đoạn, rút ngắn danh sách và đơn giản hóa các số. Một phản chứng nhỏ có thể là:

~~~text
[0]
~~~

Kiểm tra:

- Đầu vào: [0].
- Lần đảo thứ nhất: buggy_reverse([0]) trả về [].
- Lần đảo thứ hai: buggy_reverse([]) trả về [].
- Kết quả thực tế: [].
- Kết quả mong đợi: [0].
- Thuộc tính: thất bại.

Danh sách rỗng không làm thuộc tính thất bại vì đảo hai lần vẫn trả về danh sách rỗng. Danh sách một phần tử là trường hợp nhỏ hơn có thể tái hiện lỗi; giá trị phần tử không quan trọng đối với lỗi này, nên shrinker có thể đưa nó về 0.

Ví dụ cho thấy phản chứng nhỏ giúp nhìn thấy nguyên nhân: hàm bỏ phần tử cuối ngay cả khi danh sách chỉ có một phần tử. Developer có thể sửa thao tác cắt danh sách và giữ [0] làm regression test.

Lưu ý: kết quả cụ thể của shrink phụ thuộc thư viện, chiến lược sinh, thứ tự thử và phiên bản công cụ. Không nên cam kết mọi công cụ sẽ báo đúng [0]; đây là phản chứng nhỏ hợp lệ cho thuộc tính và lỗi minh họa.

## 6. Các dạng shrinking phổ biến theo kiểu dữ liệu

Shrinking hiệu quả cần hiểu cấu trúc dữ liệu. Một phép rút gọn phù hợp với số nguyên có thể không phù hợp với chuỗi Unicode hoặc một đối tượng có nhiều quan hệ phụ thuộc.

### 6.1. Số nguyên và số thực

Các hướng rút gọn thường gặp:

- Giảm độ lớn về gần 0.
- Đơn giản hóa dấu âm/dương.
- Thử các giá trị đặc biệt như 0, 1 hoặc -1.
- Thu nhỏ về giá trị sát ngưỡng nghiệp vụ.
- Giảm độ chính xác hoặc số chữ số thập phân.
- Thử các giá trị biên của kiểu dữ liệu khi lỗi liên quan đến tràn hoặc giới hạn.

Ví dụ, lỗi xuất hiện với số lượng 8.734. Shrinker có thể thử 4.367, 2.183, 1 hoặc 0 tùy chiến lược. Nhưng nếu lỗi chỉ xảy ra khi số lượng vượt 1.000, phản chứng hữu ích có thể nằm sát ngưỡng đó thay vì là số nhỏ nhất.

Không phải lúc nào “nhỏ hơn về trị tuyệt đối” cũng có nghĩa đơn giản hơn. Với ngày tháng, phiên bản, tiền tệ hoặc mã định danh, giá trị có ý nghĩa theo miền nghiệp vụ. Hãy giữ các ràng buộc như số tiền không âm, ngày kết thúc không trước ngày bắt đầu hoặc phiên bản thuộc tập được hỗ trợ.

### 6.2. Chuỗi

Các phép rút gọn chuỗi có thể gồm:

- Xóa một phần hoặc nhiều ký tự.
- Giảm độ dài.
- Thay ký tự phức tạp bằng ký tự đơn giản.
- Loại bỏ tiền tố hoặc hậu tố không cần thiết.
- Giảm số loại ký tự.
- Đơn giản hóa khoảng trắng, dấu câu hoặc ký tự Unicode.

Ví dụ, parser lỗi với một chuỗi dài có thể shrink về một ký tự đặc biệt hoặc một cặp dấu phân cách. Phản chứng ngắn giúp xác định parser sai ở escape, encoding, normalization hay xử lý chuỗi rỗng.

Không được tự ý chuẩn hóa chuỗi trong shrinker nếu normalization là một phần của đầu vào cần kiểm thử. Chẳng hạn, dấu cách, tab, newline, ký tự kết hợp Unicode và ký tự nhìn giống nhau có thể có hành vi khác nhau.

### 6.3. Danh sách và mảng

Các phép rút gọn thường gặp:

- Xóa toàn bộ danh sách hoặc một đoạn lớn.
- Xóa từng phần tử.
- Xóa các đoạn nhỏ hơn nếu lỗi vẫn còn.
- Giảm giá trị từng phần tử.
- Giữ lại thứ tự hoặc quan hệ cần thiết.
- Giảm số lượng phần tử trùng lặp.

Ví dụ, lỗi chỉ xuất hiện khi có hai phần tử trùng nhau. Shrinker có thể đưa danh sách từ [5, 9, 5, 3, 7] về [0, 0]. Hai phần tử giống nhau là đủ để tái hiện lỗi; các phần tử còn lại chỉ làm dữ liệu dài hơn.

Khi thứ tự có ý nghĩa, không được sắp xếp lại danh sách như một phép shrink tùy tiện. Nếu thuộc tính phụ thuộc vị trí, thay đổi thứ tự có thể tạo ra một tình huống khác.

### 6.4. Đối tượng và bản ghi

Với đối tượng nhiều trường, shrinker có thể:

- Loại trường tùy chọn.
- Đưa giá trị về mặc định hợp lệ.
- Giảm số phần tử trong trường danh sách.
- Giảm độ sâu của đối tượng lồng nhau.
- Đơn giản hóa từng trường hoặc nhóm trường có quan hệ.
- Giữ lại trường bắt buộc để đối tượng vẫn hợp lệ.

Ví dụ, một yêu cầu thanh toán có khách hàng, địa chỉ, danh sách mặt hàng, mã giảm giá, phương thức giao và phương thức thanh toán. Nếu lỗi chỉ phụ thuộc vào hai mặt hàng trùng mã, shrinker nên có thể loại địa chỉ phụ, mã giảm giá và các trường không liên quan, nhưng vẫn giữ những trường bắt buộc để yêu cầu được hệ thống chấp nhận.

### 6.5. Cây và cấu trúc đệ quy

Với cây cú pháp, cây biểu thức hoặc cấu trúc lồng nhau, shrinker có thể:

- Loại bỏ cây con.
- Thay cây con bằng một nút lá.
- Giảm độ sâu.
- Đơn giản hóa giá trị ở nút.
- Giảm số nhánh.
- Giữ cấu trúc hợp lệ theo grammar.

Ví dụ, parser thất bại với một biểu thức lồng sáu tầng. Shrinker có thể giảm dần các nhánh không cần thiết để tìm biểu thức ngắn nhất vẫn làm parser lỗi. Nếu grammar yêu cầu dấu ngoặc cân bằng, shrinker phải giữ cấu trúc đó hoặc chỉ tạo ứng viên hợp lệ theo grammar.

### 6.6. Map, set và dữ liệu quan hệ

Với map hoặc set, có thể loại entry, đơn giản hóa key/value và giảm kích thước. Tuy nhiên, cần lưu ý:

- Key có thể phải duy nhất.
- Thứ tự map có thể không được bảo đảm.
- Một giá trị có thể tham chiếu key khác.
- Các bản ghi có thể có khóa ngoại hoặc quan hệ cha-con.
- Việc xóa một entry có thể làm dữ liệu còn lại mất tính hợp lệ.

Khi các đối tượng phụ thuộc nhau, shrinker nên loại bỏ cả nhóm liên quan hoặc tái tạo quan hệ một cách hợp lệ.

## 7. Shrinking cho chuỗi thao tác và stateful testing

Không phải phản chứng nào cũng là một giá trị đơn. Với kiểm thử dựa trạng thái, đầu vào có thể là một chuỗi lệnh hoặc sự kiện.

Ví dụ, một test cho ví điện tử có chuỗi thao tác:

1. Tạo tài khoản.
2. Nạp tiền.
3. Tạo giao dịch chuyển tiền.
4. Hủy giao dịch.
5. Nhận callback thành công đến muộn.
6. Truy vấn số dư.

Nếu số dư bị trừ hai lần, shrinking có thể thử loại các thao tác không cần thiết, rút ngắn chuỗi và đơn giản hóa số tiền. Phản chứng cuối có thể chỉ còn tạo giao dịch, hủy giao dịch, nhận callback muộn và kiểm tra số dư.

### 7.1. Các phép rút gọn chuỗi thao tác

- Xóa một lệnh hoặc một đoạn lệnh.
- Rút ngắn số lần lặp.
- Đơn giản hóa tham số của lệnh.
- Thay một loại lệnh bằng biến thể đơn giản hơn.
- Giảm số đối tượng tham gia.
- Đơn giản hóa thứ tự khi các lệnh độc lập.
- Giữ lại các lệnh cần thiết để tạo trạng thái nguồn.

Mỗi ứng viên phải được thực thi từ trạng thái ban đầu được thiết lập lại. Nếu dùng trạng thái còn sót lại từ lần thử trước, kết quả shrinking sẽ không đáng tin cậy.

### 7.2. Giữ chuỗi thao tác hợp lệ

Một lệnh có thể chỉ hợp lệ sau khi lệnh trước tạo ra trạng thái tương ứng. Ví dụ, không thể hoàn tiền một đơn chưa thanh toán nếu hệ thống không hỗ trợ thao tác đó.

Shrinker cần biết quan hệ trước-sau hoặc dùng model để tạo chuỗi hợp lệ. Nếu xóa lệnh tạo đơn nhưng giữ lệnh thanh toán, ứng viên có thể chỉ thất bại vì vi phạm tiền điều kiện. Đó không phải phản chứng tương đương cho lỗi ban đầu.

Với stateful testing, cần lưu:
- Trạng thái ban đầu.
- Chuỗi thao tác và tham số.
- Trạng thái sau từng thao tác quan trọng.
- Sự kiện ngoài hoặc callback được mô phỏng.
- Điều kiện failure.
- Cách reset hệ thống giữa các ứng viên.

### 7.3. Rút gọn lịch thực thi đồng thời

Một lỗi concurrency có thể phụ thuộc vào thứ tự xen kẽ giữa các thao tác. Khi công cụ hỗ trợ, shrinking có thể giảm số tiến trình, số thao tác và độ phức tạp của lịch (schedule), đồng thời giữ lại thứ tự gây lỗi.

Không được thay lịch bằng một thứ tự tuần tự bất kỳ nếu lỗi chỉ xuất hiện khi hai thao tác xen kẽ. Phản chứng cần giữ lại quan hệ xảy ra trước/sau quan trọng để tái hiện race condition.

## 8. Ràng buộc và tính hợp lệ của ứng viên shrink

Một shrinker tốt cần giữ những ràng buộc làm đầu vào có ý nghĩa. Nếu không, quá trình có thể tạo ra nhiều ứng viên vô hiệu và kết thúc ở một lỗi không liên quan.

Ví dụ, một đối tượng thời gian có hai trường start và end với quy tắc end phải sau start. Nếu shrinker chỉ giảm end mà giữ start, nó có thể tạo ra end trước start. Test lúc này thất bại do dữ liệu không hợp lệ, trong khi lỗi ban đầu nằm ở phép tính thời lượng cho khoảng thời gian hợp lệ.

### 8.1. Phân loại ràng buộc

- **Ràng buộc cấu trúc:** danh sách có độ dài tối thiểu, cây có nút gốc, chuỗi tuân grammar.
- **Ràng buộc miền giá trị:** số tiền không âm, ngày hợp lệ, enum thuộc tập được hỗ trợ.
- **Ràng buộc quan hệ:** end sau start, tổng dòng bằng tổng hóa đơn, key tham chiếu tới bản ghi tồn tại.
- **Ràng buộc trạng thái:** chỉ được thanh toán khi đơn ở trạng thái chờ, chỉ được hoàn tiền khi đã thu tiền.
- **Ràng buộc môi trường:** locale, timezone, phiên bản giao thức hoặc feature flag phải phù hợp.

### 8.2. Cách giữ ràng buộc

Có thể áp dụng các cách sau:

1. **Generator có cấu trúc:** chỉ sinh đầu vào hợp lệ ngay từ đầu.
2. **Dependent generation:** sinh một giá trị dựa trên giá trị đã sinh trước đó, ví dụ chọn end sau start.
3. **Custom shrinker:** rút gọn nhiều trường cùng lúc để giữ quan hệ.
4. **Invariant-aware shrink:** sau mỗi thay đổi, kiểm tra invariant dữ liệu trước khi chạy thuộc tính.
5. **Reject invalid candidate:** loại ứng viên vi phạm tiền điều kiện nếu việc vi phạm không phải mục tiêu của test.
6. **Model-based sequence generation:** chỉ đề xuất thao tác hợp lệ theo trạng thái hiện tại.

Dùng bộ lọc điều kiện để loại quá nhiều ứng viên có thể làm shrink chậm hoặc không tìm được phản chứng nhỏ. Khi có thể, hãy thiết kế generator và shrinker để tạo trực tiếp các ứng viên hợp lệ.

### 8.3. Không loại dữ liệu sai khi lỗi cần kiểm tra dữ liệu sai

Có một ngoại lệ quan trọng: nếu thuộc tính đang kiểm tra cách hệ thống từ chối đầu vào không hợp lệ, dữ liệu sai chính là miền cần kiểm thử. Không được loại các ứng viên đó chỉ vì chúng vi phạm quy tắc đầu vào.

Ví dụ:
- Property: mọi chuỗi không đúng định dạng phải bị từ chối an toàn.
- Generator: sinh chuỗi có định dạng hợp lệ và không hợp lệ.
- Shrinker: có thể rút gọn chuỗi sai định dạng thành một ký tự hoặc một dấu phân cách vẫn phải bị từ chối.

Ràng buộc của shrinker phải phù hợp với mục tiêu thuộc tính. Giữ tính hợp lệ khi kiểm tra nghiệp vụ hợp lệ; giữ đặc tính không hợp lệ khi kiểm tra cơ chế từ chối.

## 9. Minimal, 1-minimal và giới hạn của shrinking

Một phản chứng đã được rút gọn không nhất thiết là nhỏ nhất tuyệt đối trong toàn bộ miền dữ liệu.

Các khái niệm cần phân biệt:

- **Counterexample ban đầu:** đầu vào đầu tiên làm thuộc tính thất bại.
- **Reduced counterexample:** đầu vào đã được đơn giản hóa và vẫn làm thuộc tính thất bại.
- **1-minimal theo shrink relation:** không còn ứng viên nào do các phép rút gọn trực tiếp được định nghĩa tạo ra mà vẫn thất bại.
- **Global minimum:** phản chứng nhỏ nhất theo một thước đo cụ thể trong toàn bộ miền dữ liệu hợp lệ.

Shrinker thông thường thường tìm một phản chứng cục bộ theo các phép rút gọn và thứ tự thử. Nó không bảo đảm global minimum. Một ứng viên nhỏ hơn có thể tồn tại nhưng không được shrink strategy đề xuất hoặc bị bỏ qua do giới hạn thời gian.

### 9.1. “Nhỏ nhất” phải có thước đo

Một danh sách có thể được xem là nhỏ hơn theo số phần tử, nhưng giá trị trong đó lại lớn hơn. Một chuỗi có thể ngắn hơn nhưng chứa ký tự Unicode khó đọc. Một chuỗi thao tác có thể ít lệnh hơn nhưng cần nhiều dữ liệu nền hơn.

Hãy xác định tiêu chí đơn giản hóa theo loại dữ liệu:

| Kiểu đầu vào | Thước đo thường dùng |
|---|---|
| Danh sách | Số phần tử, rồi độ phức tạp của từng phần tử. |
| Chuỗi | Độ dài, số loại ký tự và độ phức tạp ký tự. |
| Số | Khoảng cách tới giá trị đơn giản hoặc ranh giới liên quan. |
| Cây | Số nút, độ sâu và độ phức tạp payload. |
| Đối tượng | Số trường không mặc định và độ phức tạp của giá trị. |
| Chuỗi thao tác | Số lệnh, số đối tượng và độ phức tạp tham số. |
| Lịch đồng thời | Số tiến trình, số bước và số lần xen kẽ cần thiết. |

Không có một thước đo duy nhất cho mọi miền. Một phản chứng có ích cần nhỏ theo tiêu chí liên quan tới nguyên nhân lỗi và vẫn giữ đủ ngữ cảnh để tái hiện.

### 9.2. Vì sao shrinker có thể dừng sớm?

- Đã đạt giới hạn số lần đánh giá hoặc thời gian.
- Các ứng viên nhỏ hơn không được shrink strategy đề xuất.
- Failure biến mất khi thử đơn giản hóa tiếp.
- Ứng viên bị loại vì vi phạm ràng buộc.
- Failure không ổn định nên một ứng viên lúc pass, lúc fail.
- Có nhiều phản chứng cục bộ và shrinker tìm được một nhánh trước.
- Việc thiết lập môi trường hoặc trạng thái quá tốn kém.

Khi shrink dừng, hãy báo kết quả là phản chứng đã rút gọn theo chiến lược và giới hạn hiện tại. Không tự tuyên bố đó là phản chứng tối thiểu toàn cục.

## 10. Failure không ổn định và tính tái lập

Shrinking phải chạy lại thuộc tính nhiều lần. Nếu cùng một đầu vào lúc pass, lúc fail, shrinker khó biết ứng viên có thực sự giữ lỗi hay không.

Nguyên nhân thường gặp:

- Dữ liệu dùng chung giữa các test.
- Test phụ thuộc thứ tự chạy.
- Thời gian hệ thống hoặc timezone thay đổi.
- Randomness không được kiểm soát.
- Dịch vụ bên ngoài không ổn định.
- Race condition hoặc lịch concurrency khác nhau.
- Timeout phụ thuộc tải máy.
- Cleanup không hoàn tất giữa các lần chạy.

### 10.1. Xác định failure predicate ổn định

Hãy xác định điều gì được xem là cùng lỗi. Có thể là:
- Thuộc tính Boolean trả False.
- Một invariant cụ thể bị vi phạm.
- Một mã lỗi hoặc loại exception đã xác định.
- Một bản ghi bị tạo trùng.
- Một trạng thái cuối không được phép.

Nếu một ứng viên gây ra failure khác, không nên tự động coi nó là phản chứng tốt hơn cho lỗi đang điều tra. Lưu failure signature hoặc assertion ID giúp phân biệt.

### 10.2. Kiểm soát randomness và seed

Lưu seed hoặc thông tin tái hiện mà công cụ cung cấp. Seed giúp tạo lại chuỗi dữ liệu ban đầu trong môi trường tương thích, nhưng không bảo đảm tái hiện một lỗi phụ thuộc thời gian, dịch vụ ngoài hoặc concurrency.

Khi tái hiện:
- Dùng cùng phiên bản mã và thư viện.
- Dùng cùng cấu hình generator và shrinker.
- Thiết lập cùng dữ liệu ban đầu.
- Kiểm soát đồng hồ, timezone và locale nếu có ảnh hưởng.
- Giả lập dịch vụ phụ thuộc khi cần.
- Ghi rõ nếu lỗi chỉ tái hiện không ổn định.

### 10.3. Phân biệt lỗi sản phẩm với lỗi môi trường

Nếu một ứng viên chỉ thất bại vì database không sẵn sàng hoặc test server quá tải, việc shrink có thể đưa nhóm tới một phản chứng không liên quan. Hãy phân loại lỗi môi trường riêng, khắc phục hoặc cô lập nguyên nhân, rồi chạy lại PBT trước khi kết luận.

## 11. Thiết kế shrinker tùy chỉnh

Các thư viện PBT thường có chiến lược shrinking tích hợp cho kiểu dữ liệu phổ biến. Khi kiểu dữ liệu đặc thù hoặc có ràng buộc nghiệp vụ, có thể cần shrinker tùy chỉnh.

Một shrinker tùy chỉnh nên trả về các ứng viên:
- Đơn giản hơn theo tiêu chí đã chọn.
- Hợp lệ theo miền dữ liệu cần kiểm tra.
- Có khả năng giữ điều kiện failure.
- Có thứ tự thử ưu tiên hợp lý.
- Có thể tái tạo và kiểm tra lặp lại.

### 11.1. Nguyên tắc xây dựng

1. Xác định một thước đo độ phức tạp của đầu vào.
2. Định nghĩa phép rút gọn làm giảm thước đo đó.
3. Bảo đảm ứng viên giữ các ràng buộc cần thiết.
4. Tránh tạo nhiều ứng viên trùng nhau.
5. Ưu tiên phép rút gọn có khả năng làm rõ nguyên nhân.
6. Kiểm tra shrinker trên các đầu vào pass và fail.
7. Theo dõi số lần đánh giá và thời gian.

### 11.2. Ví dụ: rút gọn khoảng thời gian

Giả sử đầu vào có start và end, với điều kiện end phải sau start. Thuộc tính kiểm tra hàm tính số ngày không âm.

Một shrinker ngây thơ giảm từng trường độc lập có thể tạo end trước start. Shrinker có nhận thức về quan hệ nên:
- Giảm khoảng cách giữa hai mốc.
- Dịch cả hai mốc cùng nhau về một ngày gốc.
- Giữ end sau start.
- Thử khoảng ngắn nhất vẫn làm thuộc tính sai.

Nếu lỗi chỉ xảy ra khi khoảng thời gian đi qua ranh giới daylight saving time, shrinker cần giữ lại timezone và quan hệ ngày giờ liên quan. Nếu loại bỏ timezone, ứng viên có thể không còn tái hiện lỗi ban đầu.

### 11.3. Tránh shrinker quá đặc thù với một lỗi

Nếu shrinker chỉ tạo đúng một dạng phản chứng đã biết, nó có thể không hữu ích cho những lỗi khác. Hãy thiết kế các phép rút gọn tổng quát theo cấu trúc dữ liệu và giữ quy tắc nghiệp vụ ở lớp generator/model.

Với kiểu dữ liệu mới, hãy viết ví dụ kiểm tra shrinker: ứng viên có thực sự đơn giản hơn không, có giữ tính hợp lệ không, và có thể rút gọn nhiều dạng đầu vào khác nhau không?

## 12. Quy trình điều tra phản chứng sau khi shrinking

Một phản chứng nhỏ vẫn cần được phân tích và chuyển thành hành động sửa lỗi.

### Bước 1: Lưu phản chứng và bối cảnh

Ghi đầu vào ban đầu, đầu vào cuối, seed, phiên bản mã, môi trường, cấu hình generator/shrinker và failure signature.

### Bước 2: Tái hiện độc lập

Chạy lại test với phản chứng cuối trên môi trường ổn định. Xác nhận lỗi còn xảy ra và failure giống với lỗi cần điều tra.

### Bước 3: Tìm quy tắc bị vi phạm

Đối chiếu kết quả thực tế với property, invariant, hợp đồng API hoặc quy tắc nghiệp vụ. Xác định điều kiện tối thiểu làm sai lệch xuất hiện.

### Bước 4: Phân tích shrink trace

Xem những thành phần nào đã bị loại và những giá trị nào đã được đơn giản hóa. Điều này giúp hiểu lỗi phụ thuộc vào:
- Số lượng phần tử.
- Giá trị cụ thể.
- Thứ tự.
- Quan hệ giữa các trường.
- Một thao tác hoặc sự kiện.
- Một ranh giới dữ liệu hoặc thời gian.

### Bước 5: Xác định nguyên nhân gốc

Phân biệt lỗi trong thuật toán, xử lý dữ liệu, trạng thái, đồng bộ, fixture, generator hoặc property. Property cũng có thể được viết sai hoặc thiếu tiền điều kiện; hãy kiểm tra lại hợp đồng trước khi sửa code.

### Bước 6: Tạo regression test

Chuyển phản chứng cuối thành một test cố định có tên mô tả hành vi. Giữ property-based test để tiếp tục khám phá các đầu vào khác. Regression test bảo vệ lỗi đã biết; PBT tiếp tục tìm các trường hợp chưa biết.

### Bước 7: Chạy lại sau khi sửa

Chạy regression test, property-based test và các kiểm thử liên quan. Xác minh lỗi cũ không tái xuất hiện và thay đổi không làm hỏng thuộc tính khác.

### Bước 8: Ghi truy vết

Liên kết property, phản chứng, defect, thay đổi code và test hồi quy. Nếu property được thay đổi, ghi lý do và người xác nhận quy tắc nghiệp vụ.

## 13. Ví dụ thứ hai: thu nhỏ chuỗi thao tác tạo đơn

Giả sử một hệ thống bán hàng có property:

**Sau khi cùng một yêu cầu tạo đơn được gửi lại với cùng idempotency key, hệ thống chỉ tạo một đơn và một lần giữ tồn kho.**

Một test stateful có thể sinh chuỗi thao tác:
- Tạo giỏ hàng.
- Gửi yêu cầu tạo đơn.
- Mô phỏng timeout ở phía client.
- Gửi lại yêu cầu với cùng key.
- Nhận phản hồi.
- Truy vấn đơn và tồn kho.

Nếu hệ thống tạo hai đơn, property thất bại. Shrinker có thể thử loại các thao tác không cần thiết, nhưng cần giữ:
- Một giỏ hàng hợp lệ.
- Hai lần gửi cùng yêu cầu và cùng key.
- Điều kiện timeout hoặc mất phản hồi nếu đó là yếu tố kích hoạt.
- Assertion về số đơn và số lượng tồn kho.

Phản chứng có thể được rút về chuỗi:

~~~text
1. SubmitOrder(cart, key=K) -> server tạo đơn O1, client timeout.
2. SubmitOrder(cart, key=K) -> server tạo đơn O2.
3. QueryOrders(key=K) -> có 2 đơn.
~~~

Expected result theo property là chỉ một đơn được tạo. Shrinking không nên loại lần gửi thứ hai, vì đó là thao tác cần thiết để tái hiện lỗi. Nó cũng không nên đổi key ở lần gửi thứ hai, vì khi đó test đang kiểm tra một nghiệp vụ khác.

Ví dụ cho thấy shrinker cần giữ điều kiện có ý nghĩa với failure, không chỉ làm số thao tác ít nhất. Một phản chứng ba bước có thể hữu ích hơn một chuỗi ngắn hơn nhưng không còn mô phỏng timeout và retry cùng key.

## 14. Những sai lầm thường gặp khi dùng shrinking

- **Chỉ cắt dữ liệu một lần:** ứng viên có thể không còn làm lỗi xuất hiện. Hãy chạy lại property cho từng ứng viên.
- **Chấp nhận mọi loại failure:** shrinker có thể đổi từ lỗi nghiệp vụ sang lỗi fixture hoặc môi trường. Hãy xác định failure predicate và failure signature.
- **Làm mất ràng buộc:** ứng viên trở thành dữ liệu không hợp lệ và chỉ kích hoạt lỗi xác thực. Hãy dùng generator hoặc shrinker có nhận thức về quan hệ.
- **Coi phản chứng cuối là nhỏ nhất tuyệt đối:** shrinker thường chỉ tối thiểu theo phép rút gọn và giới hạn của nó. Hãy mô tả đúng mức minimality.
- **Chỉ rút gọn giá trị, không rút gọn cấu trúc:** danh sách, cây hoặc chuỗi thao tác vẫn quá lớn. Hãy ưu tiên loại bỏ thành phần không cần thiết.
- **Chỉ rút gọn cấu trúc, không đơn giản hóa giá trị:** phản chứng vẫn chứa số hoặc chuỗi khó đọc. Hãy thêm phép đơn giản hóa từng giá trị.
- **Rút gọn từng trường độc lập:** các trường phụ thuộc nhau có thể trở nên mâu thuẫn. Hãy shrink theo nhóm hoặc theo quan hệ.
- **Không reset trạng thái giữa các lần thử:** một ứng viên bị ảnh hưởng bởi lần chạy trước. Hãy thiết lập lại fixture cho mỗi lần đánh giá.
- **Không kiểm soát randomness:** không thể tái hiện lỗi hoặc failure thay đổi giữa các lần chạy. Hãy lưu seed và cấu hình.
- **Tắt PBT sau khi đã có regression test:** lỗi đã biết được bảo vệ nhưng lỗi mới không còn được khám phá. Hãy giữ cả regression test và property test.
- **Dùng shrinker quá chậm:** quá nhiều ứng viên khiến thời gian điều tra tăng. Hãy loại ứng viên trùng, ưu tiên phép rút gọn có giá trị và giới hạn chi phí có chủ đích.
- **Sửa property để test pass mà không xác nhận quy tắc:** có thể che lỗi sản phẩm bằng một thuộc tính sai. Hãy đối chiếu hợp đồng và người sở hữu nghiệp vụ.

## 15. Checklist trước khi bàn giao phản chứng

Trước khi báo cáo một lỗi được tìm bằng PBT và shrinking, hãy xác nhận:

- Property mô tả một quy tắc hoặc invariant có căn cứ.
- Generator tạo dữ liệu thuộc miền cần kiểm thử.
- Phản chứng ban đầu đã được lưu.
- Failure predicate được xác định rõ.
- Shrinker kiểm tra lại property trên từng ứng viên.
- Các phép rút gọn giữ những ràng buộc cần thiết.
- Phản chứng cuối vẫn tái hiện cùng lỗi cần điều tra.
- Mức tối thiểu được mô tả đúng theo shrink strategy.
- Seed, phiên bản, cấu hình và môi trường được lưu.
- Fixture và trạng thái được reset giữa các lần thử.
- Shrink trace hoặc các bước rút gọn quan trọng có thể xem lại.
- Expected result và kết quả thực tế được ghi rõ.
- Regression test được tạo cho phản chứng đã xác nhận.
- Property-based test vẫn được giữ để khám phá thêm.
- Defect liên kết tới property, phản chứng và bằng chứng thực thi.

## 16. Nguyên tắc thực hành

Hãy xem shrinking là bước giúp biến một failure khó hiểu thành một phản chứng dễ phân tích. Bắt đầu với property có expected result rõ, generator đúng miền và dữ liệu có thể tái lập. Khi property thất bại, xác định failure cần giữ lại, rồi thử giảm cấu trúc và giá trị theo các phép rút gọn phù hợp. Mỗi ứng viên phải được đánh giá lại trong điều kiện kiểm soát và vẫn phải thể hiện cùng sai lệch cần điều tra.

Một phản chứng nhỏ có giá trị khi nó vẫn hợp lệ theo mục tiêu kiểm thử, tái hiện được lỗi và chỉ giữ những yếu tố cần thiết. Không nên đồng nhất phản chứng đã shrink với nghiệm nhỏ nhất tuyệt đối. Khi lưu seed, shrink trace, expected result và regression test, nhóm có thể biến kết quả khám phá của PBT thành bằng chứng có thể tái hiện và duy trì lâu dài.
