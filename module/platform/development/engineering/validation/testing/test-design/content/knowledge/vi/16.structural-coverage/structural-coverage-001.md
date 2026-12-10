# Thiết kế hộp trắng từ cấu trúc điều khiển của mã

Yêu cầu nghiệp vụ cho biết hệ thống phải làm gì; mã nguồn cho thấy hệ thống thực hiện điều đó qua những nhánh, điều kiện, vòng lặp và xử lý ngoại lệ nào. Khi chỉ kiểm thử theo ví dụ đầu vào và đầu ra, một số nhánh trong mã có thể chưa từng được chạy. Lỗi có thể nằm trong nhánh hiếm gặp, điều kiện kết hợp, vòng lặp rỗng hoặc đoạn xử lý lỗi mà luồng thông thường không đi qua.

**Kiểm thử hộp trắng (white-box testing)** sử dụng hiểu biết về cấu trúc bên trong của chương trình để thiết kế dữ liệu và đường thực thi. Một cách tiếp cận quan trọng là phân tích cấu trúc điều khiển, xác định các câu lệnh, nhánh và đường đi, sau đó chọn test case để thực thi những phần cần kiểm tra.

Bao phủ cấu trúc giúp trả lời câu hỏi “mã nào đã được thực thi?”. Nó không tự trả lời “hành vi có đúng yêu cầu không?”. Vì vậy, mỗi test vẫn cần mục tiêu nghiệp vụ, kết quả mong đợi, khẳng định có ý nghĩa và liên kết truy vết. Mức bao phủ cao là bằng chứng về phạm vi thực thi, không phải chứng nhận rằng hệ thống không còn lỗi.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Đọc cấu trúc điều khiển và nhận diện điểm vào, điểm ra, điều kiện, nhánh, vòng lặp và xử lý ngoại lệ.
- Phân biệt bao phủ câu lệnh, nhánh, điều kiện, điều kiện/quyết định, MC/DC và đường đi.
- Thiết kế test case từ các nhánh và điều kiện trong mã.
- Chọn dữ liệu để kiểm tra vòng lặp ở các trường hợp 0, 1, nhiều và giới hạn.
- Nhận diện đường thực thi không thể đạt tới hoặc bị che khuất bởi điều kiện trước đó.
- Dùng độ phức tạp chu trình để ước lượng số đường đi độc lập cần xem xét.
- Kết hợp kết quả bao phủ mã với yêu cầu, quy tắc nghiệp vụ và rủi ro.
- Đọc báo cáo coverage và xử lý các vùng chưa được bao phủ một cách có căn cứ.

## 1. Kiểm thử hộp trắng và cấu trúc điều khiển

Kiểm thử hộp trắng dùng cấu trúc bên trong của chương trình để thiết kế test. Người kiểm thử có thể xem mã, sơ đồ luồng điều khiển, điểm gọi hàm, điều kiện, vòng lặp và các nhánh xử lý lỗi.

Ví dụ, một chức năng xác định người học có được ghi danh hay không có thể gồm:

1. Kiểm tra tài khoản đang hoạt động.
2. Kiểm tra vai trò có phải người học.
3. Kiểm tra khóa học còn mở và còn chỗ.
4. Trả về kết quả cho phép hoặc từ chối.

Hai đầu vào có thể cùng nhận kết quả “từ chối” nhưng đi qua các nhánh khác nhau. Một test chỉ kiểm tra kết quả cuối không cho biết nhánh từ chối vì tài khoản bị khóa đã được chạy hay chưa, nhánh từ chối vì vai trò sai đã được chạy hay chưa.

### 1.1. Cấu trúc điều khiển là gì?

Các thành phần thường gặp:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Điểm vào | Nơi bắt đầu thực thi hàm hoặc chương trình | Gọi hàm kiểm tra ghi danh |
| Câu lệnh tuần tự | Thực thi theo thứ tự | Gán biến, tính tổng, gọi hàm |
| Điểm quyết định | Chọn nhánh dựa trên biểu thức logic | if, else if, switch |
| Vòng lặp | Lặp lại một nhóm câu lệnh | for, while, foreach |
| Điểm thoát | Kết thúc hàm hoặc một đường thực thi | return, break, throw |
| Xử lý ngoại lệ | Chuyển luồng khi có lỗi | try, catch, finally |
| Điểm hợp nhất | Nhiều nhánh quay lại một luồng chung | Các nhánh if cùng tiếp tục |

### 1.2. Đồ thị luồng điều khiển

**Đồ thị luồng điều khiển (Control Flow Graph - CFG)** biểu diễn các khối lệnh và khả năng chuyển từ khối này sang khối khác:

- Nút (node) biểu diễn một câu lệnh hoặc một khối lệnh tuần tự.
- Cạnh (edge) biểu diễn khả năng chuyển điều khiển giữa hai nút.
- Nút quyết định có nhiều cạnh đi ra, thường tương ứng với kết quả đúng/sai hoặc nhiều nhánh switch.
- Nút vào và nút ra xác định điểm bắt đầu và kết thúc của hàm hoặc đoạn mã đang phân tích.

Ví dụ đơn giản:

~~~mermaid
flowchart TD
    A[Bắt đầu] --> B[Đọc trạng thái tài khoản]
    B --> C{Tài khoản hoạt động?}
    C -- Không --> D[Trả về từ chối]
    C -- Có --> E{Đủ điều kiện tiên quyết?}
    E -- Không --> D
    E -- Có --> F[Cho phép tiếp tục]
    D --> G[Kết thúc]
    F --> G
~~~

CFG giúp xác định nhánh cần dữ liệu nào để đi qua. Khi một nhánh không thể đạt tới, cần xem lại điều kiện, tiền điều kiện hoặc mã nguồn trước khi cố tạo test cho nó.

## 2. Các mức bao phủ cấu trúc

Bao phủ cấu trúc có nhiều tiêu chí. Mỗi tiêu chí kiểm tra một khía cạnh khác nhau; không nên dùng một tỷ lệ duy nhất để đại diện cho tất cả.

### 2.1. Bao phủ câu lệnh (Statement Coverage)

Bao phủ câu lệnh đo tỷ lệ các câu lệnh có thể thực thi đã được chạy ít nhất một lần.

\[
\text{Statement Coverage} =
\frac{\text{Số câu lệnh thực thi đã chạy}}
{\text{Tổng số câu lệnh thực thi trong phạm vi}}
\times 100\%
\]

Ví dụ, một hàm có nhánh if và else. Nếu test chỉ đi qua nhánh if, các câu lệnh trong else chưa được thực thi. Muốn bao phủ câu lệnh, cần ít nhất một test đi qua mỗi câu lệnh có thể thực thi.

Giới hạn: chạy được mọi câu lệnh không có nghĩa là mọi kết quả của điều kiện đã được kiểm tra. Một test có thể đi qua một câu lệnh trong nhánh đúng mà chưa từng đi qua nhánh sai.

### 2.2. Bao phủ nhánh hoặc quyết định (Branch/Decision Coverage)

Bao phủ nhánh đo tỷ lệ các kết quả chuyển điều khiển của điểm quyết định đã được thực thi. Với một điều kiện nhị phân, cần kiểm tra cả kết quả đúng và sai.

\[
\text{Branch Coverage} =
\frac{\text{Số nhánh đã thực thi}}
{\text{Tổng số nhánh trong phạm vi}}
\times 100\%
\]

Ví dụ, với if/else, test phải đi qua cả nhánh if và nhánh else. Với switch, cần xem các nhánh case và default theo định nghĩa của công cụ và ngôn ngữ.

Bao phủ nhánh thường mạnh hơn bao phủ câu lệnh vì nó yêu cầu thực thi cả hai hướng của quyết định. Tuy nhiên, một quyết định có thể gồm nhiều điều kiện con; bao phủ nhánh không nhất thiết làm từng điều kiện con nhận cả hai giá trị.

### 2.3. Bao phủ điều kiện (Condition Coverage)

Một quyết định có thể chứa nhiều điều kiện nguyên tử. Bao phủ điều kiện yêu cầu mỗi điều kiện con nhận cả giá trị đúng và sai ít nhất một lần.

Ví dụ:

~~~text
if (isActive && hasPermission) {
    allow();
} else {
    deny();
}
~~~

Hai điều kiện là:

- isActive
- hasPermission

Bao phủ điều kiện yêu cầu mỗi điều kiện con được quan sát ở cả true và false. Tuy nhiên, điều này không tự bảo đảm cả nhánh đúng và nhánh sai của toàn bộ quyết định đã được thực thi.

### 2.4. Bao phủ điều kiện/quyết định (Condition/Decision Coverage)

Tiêu chí này kết hợp hai yêu cầu:

- Mỗi điều kiện con nhận cả true và false.
- Toàn bộ quyết định nhận cả true và false.

Nó giúp phát hiện trường hợp các điều kiện con đã thay đổi giá trị nhưng kết quả quyết định tổng thể vẫn chưa được kiểm tra đầy đủ.

### 2.5. MC/DC

**Modified Condition/Decision Coverage (MC/DC)** yêu cầu chứng minh mỗi điều kiện nguyên tử có thể độc lập làm thay đổi kết quả của quyết định, trong khi các điều kiện còn lại được giữ cố định theo cách phù hợp.

Với quyết định A OR B, có thể chứng minh ảnh hưởng độc lập bằng các cặp:

- Giữ B = false, đổi A từ false sang true; kết quả quyết định đổi từ false sang true.
- Giữ A = false, đổi B từ false sang true; kết quả quyết định đổi từ false sang true.

MC/DC thường được sử dụng trong các lĩnh vực có yêu cầu bảo đảm phần mềm nghiêm ngặt. Cần tuân theo định nghĩa MC/DC, quy tắc short-circuit và cách đo của tiêu chuẩn hoặc công cụ áp dụng; không tự tuyên bố đạt MC/DC chỉ dựa trên số lượng test.

### 2.6. Bao phủ đường đi (Path Coverage)

Bao phủ đường đi xem xét các chuỗi nhánh từ điểm vào đến điểm ra. Một đường đi là một chuỗi cạnh được thực thi trong CFG.

Bao phủ mọi đường đi thường không khả thi với chương trình thực tế:

- Vòng lặp có thể tạo ra số lần lặp không giới hạn.
- Nhiều điều kiện kết hợp làm số đường đi tăng nhanh.
- Một số đường đi không thể xảy ra do ràng buộc dữ liệu.

Vì vậy, nhóm thường chọn đường đi độc lập, đường đi quan trọng theo nghiệp vụ, đường đi có rủi ro cao hoặc giới hạn số lần lặp.

### 2.7. Bao phủ vòng lặp và xử lý ngoại lệ

Với vòng lặp, cần kiểm tra các tình huống:

- Không có phần tử để lặp.
- Có đúng một phần tử.
- Có nhiều phần tử.
- Đạt giới hạn cho phép.
- Vượt giới hạn hoặc gặp điều kiện dừng.
- Thoát sớm bằng break, return hoặc exception nếu có.

Với xử lý ngoại lệ, cần kiểm tra:

- Không có lỗi: đi qua luồng bình thường.
- Lỗi có thể bắt: đi vào catch tương ứng.
- Lỗi ở một bước trước khi có tác dụng phụ.
- Lỗi sau khi một tác dụng phụ đã xảy ra.
- finally hoặc cleanup vẫn chạy khi có lỗi.

Không phải mọi exception đều cần được kích hoạt trong mọi test. Ưu tiên những loại lỗi có hợp đồng xử lý rõ, có thể xảy ra trong vận hành hoặc có ảnh hưởng lớn.

## 3. Ví dụ: thiết kế test từ các nhánh của hàm ghi danh

Xét hàm giả định sau:

~~~javascript
function canEnroll(user, course) {
  if (!user.active) return false;
  if (user.role !== "learner") return false;
  if (!course.registrationOpen || course.remainingSeats <= 0) return false;
  return true;
}
~~~

Hàm có ba quyết định:

- D1: tài khoản có đang hoạt động không?
- D2: vai trò có phải người học không?
- D3: đăng ký đã đóng hoặc không còn chỗ không?

Ở D3 có hai điều kiện con:

- C3a: đăng ký đã đóng?
- C3b: số chỗ còn lại nhỏ hơn hoặc bằng 0?

### 3.1. Tập test cơ sở

| Test | Tài khoản hoạt động | Vai trò | Đăng ký mở | Số chỗ | Kết quả |
|---|---|---|---|---:|---|
| TC-01 | Có | Người học | Có | 1 | Cho phép |
| TC-02 | Không | Người học | Có | 1 | Từ chối tại D1 |
| TC-03 | Có | Giảng viên | Có | 1 | Từ chối tại D2 |
| TC-04 | Có | Người học | Không | 1 | Từ chối tại D3 vì đăng ký đóng |
| TC-05 | Có | Người học | Có | 0 | Từ chối tại D3 vì hết chỗ |

Các test được thiết kế để giữ các điều kiện trước đó ở trạng thái cho phép khi cần đi đến một quyết định phía sau. Ví dụ, TC-04 phải có tài khoản hoạt động và vai trò người học để thực sự tới D3.

### 3.2. Bao phủ câu lệnh và nhánh

TC-01 thực thi các điều kiện và câu lệnh trên đường cho phép, bao gồm return true. TC-02 thực thi câu lệnh từ chối tại D1. TC-03 thực thi câu lệnh từ chối tại D2. TC-04 thực thi câu lệnh từ chối tại D3.

Với bốn test TC-01 đến TC-04:

- Mỗi nhánh true/false của D1, D2 và D3 đều được thực thi.
- Các câu lệnh return false ở ba điểm từ chối và return true đều được thực thi.
- Bao phủ câu lệnh và nhánh đạt 100% trong phạm vi đoạn mã minh họa.

TC-05 vẫn cần thiết để kiểm tra điều kiện con số chỗ bằng 0. Nó không tạo thêm một nhánh tổng thể mới ở D3, nhưng kiểm tra một nguyên nhân khác dẫn đến nhánh từ chối.

### 3.3. Bao phủ điều kiện và MC/DC tại D3

Đặt:

- A = đăng ký đã đóng.
- B = số chỗ còn lại nhỏ hơn hoặc bằng 0.
- D3 = A OR B.

Các giá trị liên quan:

| Test | A | B | D3 | Ý nghĩa |
|---|---|---|---|---|
| TC-01 | False | False | False | Đăng ký mở và còn chỗ |
| TC-04 | True | False | True | Đăng ký đóng dù còn chỗ |
| TC-05 | False | True | True | Đăng ký mở nhưng hết chỗ |

Ba test này cho thấy:

- A đổi từ false sang true trong khi B giữ false làm D3 đổi từ false sang true.
- B đổi từ false sang true trong khi A giữ false làm D3 đổi từ false sang true.
- Cả A và B đều có giá trị true và false.
- D3 có kết quả true và false.

Do đó, các test cung cấp các cặp độc lập để chứng minh ảnh hưởng logic của từng điều kiện tại D3. Với biểu thức short-circuit, công cụ có thể phân biệt điều kiện được đánh giá và điều kiện bị bỏ qua. Khi cần chứng minh MC/DC theo một tiêu chuẩn cụ thể, phải kiểm tra quy tắc masking và kết quả instrument của công cụ.

### 3.4. Điều test không chứng minh

Ngay cả khi đoạn mã đạt bao phủ câu lệnh, nhánh và điều kiện theo ví dụ, test vẫn chưa chứng minh:

- Người học có thực sự đủ điều kiện tiên quyết theo yêu cầu hay không.
- Việc giữ chỗ có nguyên tử khi nhiều người gửi đồng thời hay không.
- Số chỗ âm hoặc dữ liệu null được xử lý đúng hay không.
- Hàm có được gọi đúng thời điểm trong quy trình ghi danh hay không.
- Hệ thống có tạo giao dịch hoặc sự kiện không mong muốn ở lớp khác hay không.

Những nội dung này cần test theo yêu cầu, giá trị biên, tích hợp, đồng thời hoặc kiểm thử đầu cuối phù hợp.

## 4. Từ mã nguồn đến test case

Không nên bắt đầu bằng việc chạy công cụ coverage rồi cố tạo dữ liệu ngẫu nhiên để tăng tỷ lệ. Hãy đọc cấu trúc và xác định mục tiêu trước.

### 4.1. Quy trình thiết kế

1. **Xác định phạm vi mã.** Chọn hàm, lớp, module hoặc thành phần cần kiểm tra và yêu cầu liên quan.
2. **Đọc luồng điều khiển.** Đánh dấu if, switch, toán tử logic, vòng lặp, return, throw và catch.
3. **Vẽ CFG khi cần.** Tách khối lệnh và cạnh chuyển điều khiển.
4. **Liệt kê điều kiện và nhánh.** Ghi từng điều kiện nguyên tử và kết quả có thể có.
5. **Xác định dữ liệu kích hoạt.** Tìm giá trị đầu vào, trạng thái hoặc mock cần thiết để đi qua từng nhánh.
6. **Chọn tiêu chí bao phủ.** Câu lệnh, nhánh, điều kiện, MC/DC, vòng lặp hoặc đường đi theo yêu cầu và rủi ro.
7. **Viết test có oracle.** Nêu kết quả, tác dụng phụ và trạng thái mong đợi.
8. **Thực thi và xem báo cáo.** Xác định câu lệnh hoặc nhánh chưa được chạy.
9. **Phân tích vùng chưa bao phủ.** Xác định đó là thiếu test, không thể đạt tới, không thuộc phạm vi hay mã thừa.
10. **Cập nhật truy vết.** Liên kết test với yêu cầu, quy tắc và vùng mã liên quan.

### 4.2. Bảng phân tích nhánh

Trước khi viết test, có thể lập bảng:

| Mã | Vị trí / quyết định | Điều kiện | Nhánh cần chạy | Dữ liệu để kích hoạt | Test case |
|---|---|---|---|---|---|
| D1-T | Kiểm tra tài khoản | user.active là true | Cho phép đi tiếp | Tài khoản hoạt động | TC-01 |
| D1-F | Kiểm tra tài khoản | user.active là false | Từ chối | Tài khoản bị khóa | TC-02 |
| D2-T | Kiểm tra vai trò | role là learner | Cho phép đi tiếp | Người học | TC-01 |
| D2-F | Kiểm tra vai trò | role khác learner | Từ chối | Giảng viên | TC-03 |
| D3-T | Kiểm tra đăng ký/chỗ | A OR B là true | Từ chối | Đóng đăng ký hoặc hết chỗ | TC-04, TC-05 |
| D3-F | Kiểm tra đăng ký/chỗ | A và B đều false | Cho phép | Đăng ký mở, còn chỗ | TC-01 |

Bảng giúp phát hiện sớm nhánh nào chưa có dữ liệu thử và test nào đang chịu trách nhiệm bao phủ nhánh đó.

## 5. Bao phủ điều kiện trong biểu thức logic

Các quyết định có thể chứa AND, OR, NOT và nhiều điều kiện lồng nhau. Nếu chỉ kiểm tra kết quả cuối, một điều kiện con có thể luôn nhận cùng một giá trị.

### 5.1. AND và OR

Với A AND B, quyết định chỉ true khi cả A và B true. Với A OR B, quyết định true khi ít nhất một điều kiện true.

| A | B | A AND B | A OR B |
|---|---|---|---|
| False | False | False | False |
| False | True | False | True |
| True | False | False | True |
| True | True | True | True |

Để bao phủ điều kiện, cần thiết kế test sao cho mỗi điều kiện con nhận cả true và false. Để bao phủ nhánh, cần kết quả tổng thể true và false. Để đạt MC/DC, cần chỉ ra từng điều kiện con có thể độc lập làm thay đổi kết quả quyết định.

### 5.2. Điều kiện lồng nhau và short-circuit

Ngôn ngữ lập trình có thể dừng đánh giá biểu thức khi đã biết kết quả:

- Với A AND B, nếu A false thì B có thể không được đánh giá.
- Với A OR B, nếu A true thì B có thể không được đánh giá.

Điều này ảnh hưởng đến báo cáo condition coverage và MC/DC. Một test có thể đặt giá trị cho B nhưng B không thực sự được thực thi. Cần đọc định nghĩa của công cụ và tiêu chuẩn đang áp dụng, đặc biệt khi phần mềm có yêu cầu MC/DC nghiêm ngặt.

Nếu một điều kiện con bị che khuất do short-circuit, có thể cần test bổ sung để khiến điều kiện đó được đánh giá. Không thay đổi mã chỉ để đạt một con số coverage nếu thay đổi làm sai ngữ nghĩa hoặc không thuộc phạm vi công việc.

### 5.3. Điều kiện có nhiều giá trị

Không phải quyết định nào cũng là true/false. Switch hoặc pattern matching có thể có nhiều nhánh:

~~~text
switch (payment.status) {
  case "PENDING": return waitForResult();
  case "PAID": return confirmEnrollment();
  case "DECLINED": return releaseReservation();
  default: return markForReview();
}
~~~

Cần kiểm tra từng trạng thái được hỗ trợ và nhánh default. Nếu một trạng thái được cho là không thể xuất hiện, cần có căn cứ từ hợp đồng hoặc mô hình trạng thái; nếu API bên ngoài có thể gửi giá trị lạ, nhánh default thường cần được kiểm tra.

## 6. Bao phủ vòng lặp

Vòng lặp có thể lỗi ở số lần lặp, điều kiện dừng, cập nhật biến đếm, phần tử đầu/cuối hoặc thao tác khi danh sách rỗng.

Ví dụ:

~~~javascript
function countInvalid(items) {
  let invalid = 0;
  for (const item of items) {
    if (!item.valid) {
      invalid += 1;
    }
  }
  return invalid;
}
~~~

Một bộ test cơ bản:

| Test | Danh sách | Kết quả mong đợi | Mục tiêu |
|---|---|---:|---|
| TC-LOOP-01 | Rỗng | 0 | Vòng lặp 0 lần |
| TC-LOOP-02 | Một phần tử hợp lệ | 0 | Vòng lặp 1 lần, nhánh false |
| TC-LOOP-03 | Một phần tử không hợp lệ | 1 | Vòng lặp 1 lần, nhánh true |
| TC-LOOP-04 | Nhiều phần tử trộn hợp lệ/không hợp lệ | Đếm đúng | Nhiều lần lặp và cả hai nhánh |
| TC-LOOP-05 | Kích thước tối đa được hỗ trợ | Theo số phần tử không hợp lệ | Kiểm tra giới hạn |

Nếu có giới hạn số phần tử, cần thêm giá trị ngay dưới, tại và ngay trên giới hạn theo hợp đồng. Nếu vòng lặp có break hoặc continue, cần test để xác minh điều kiện dừng và việc bỏ qua phần tử.

### 6.1. Vòng lặp lồng nhau

Vòng lặp lồng nhau có thể tạo số lần thực thi tăng theo tích kích thước của các tập dữ liệu. Cần xem xét:

- Tập ngoài rỗng.
- Tập ngoài có phần tử nhưng tập trong rỗng.
- Mỗi tập có một phần tử.
- Nhiều phần tử ở cả hai mức.
- Phần tử gây lỗi ở đầu, giữa hoặc cuối.
- Điều kiện thoát sớm trong vòng lặp trong và vòng lặp ngoài.

Không cần kiểm tra mọi kích thước lớn nếu rủi ro thấp; hãy chọn kích thước đại diện và giới hạn theo rủi ro, độ phức tạp và tài nguyên.

## 7. Bao phủ đường đi và độ phức tạp chu trình

Một chương trình có nhiều điểm quyết định sẽ có nhiều đường đi. Bao phủ mọi đường đi có thể bất khả thi khi có vòng lặp hoặc nhiều điều kiện.

**Độ phức tạp chu trình (Cyclomatic Complexity)** ước lượng số đường đi độc lập tuyến tính trong CFG. Với một đồ thị liên thông đơn, công thức phổ biến là:

\[
V(G) = E - N + 2
\]

Trong đó:

- E là số cạnh của đồ thị.
- N là số nút.

Với CFG có P thành phần liên thông, công thức tổng quát là:

\[
V(G) = E - N + 2P
\]

Trong mã có cấu trúc điều khiển thông thường, có thể ước lượng bằng số điểm quyết định cộng 1, nếu tính theo cùng một quy ước và xử lý đúng các nhánh phức tạp.

Chỉ số này hỗ trợ nhận diện độ phức tạp và số đường đi độc lập cần xem xét. Nó không tự sinh test case và không bảo đảm bao phủ mọi đường đi thực tế.

### 7.1. Đường đi độc lập

Đường đi độc lập là đường đi có ít nhất một cạnh không xuất hiện trong các đường đi đã chọn trước đó. Một tập đường đi độc lập có thể giúp thiết kế test cơ bản để đi qua các cạnh trong CFG.

Sau khi chọn đường đi, cần tìm dữ liệu đầu vào khiến chương trình thực thi đúng đường đó. Nếu đường đi không thể đạt tới, hãy xem xét:

- Điều kiện tiền đề không thể đồng thời thỏa.
- Dữ liệu bị chuẩn hóa hoặc kiểm tra ở lớp trước.
- Mã chết hoặc nhánh không thể xảy ra.
- Mô hình CFG chưa phản ánh đúng luồng thực tế.

### 7.2. Không đồng nhất đường đi độc lập với mọi đường đi

Bao phủ một tập đường đi độc lập không có nghĩa đã thử mọi thứ tự nhánh hoặc mọi số lần lặp. Nó là cách chọn một tập đại diện để bao phủ cấu trúc cạnh. Các đường đi quan trọng theo nghiệp vụ, các vòng lặp và lỗi ngoại lệ vẫn cần được chọn riêng.

## 8. Xử lý ngoại lệ và đường đi lỗi

Luồng lỗi thường bị bỏ qua vì test chỉ tập trung vào kết quả thành công. Tuy nhiên, xử lý ngoại lệ có thể chứa các tác dụng phụ quan trọng như giải phóng tài nguyên, rollback hoặc ghi audit.

Ví dụ:

~~~text
try {
    reservation = reserveSeat(courseId, learnerId);
    payment = charge(amount, idempotencyKey);
    confirmEnrollment(reservation, payment);
} catch (PaymentDeclined error) {
    releaseSeat(reservation);
    recordFailure(error);
} finally {
    closeTemporaryResources();
}
~~~

Các test nên xem xét:

| Tình huống | Đường đi | Kết quả cần xác minh |
|---|---|---|
| Mọi bước thành công | try hoàn tất | Ghi danh được xác nhận; tài nguyên tạm được đóng |
| Giữ chỗ thất bại | Lỗi trước thanh toán | Không gọi cổng thanh toán |
| Thanh toán bị từ chối | Đi vào catch tương ứng | Giải phóng chỗ và ghi nhận thất bại |
| Lỗi khi xác nhận ghi danh | Lỗi sau thanh toán | Thực hiện retry hoặc bù trừ theo chính sách |
| Lỗi trong cleanup | finally gặp lỗi | Lỗi được ghi nhận và không che mất lỗi gốc theo hợp đồng |

Ví dụ chỉ minh họa cấu trúc. Trong hệ thống thực, cần xác định transaction, thứ tự gọi, hành động bù trừ và trạng thái cuối. Không giả định finally luôn bảo đảm cleanup thành công nếu chính cleanup cũng có thể thất bại.

### 8.1. Kiểm tra catch cụ thể và catch tổng quát

Nếu có nhiều catch, cần xác định loại exception nào đi vào từng nhánh. Test nên xác minh:

- Exception cụ thể được xử lý bởi catch tương ứng.
- Exception không thuộc nhóm cụ thể đi vào catch tổng quát nếu có.
- Exception không được bắt sẽ truyền ra đúng tầng theo hợp đồng.
- Không có catch rộng làm nuốt lỗi và trả kết quả thành công giả.

## 9. Từ báo cáo coverage đến quyết định kiểm thử

Báo cáo coverage thường hiển thị câu lệnh, nhánh hoặc điều kiện chưa được thực thi. Không nên chỉ nhìn phần trăm tổng. Hãy mở chi tiết vùng chưa bao phủ và xác định nguyên nhân.

| Trạng thái vùng mã | Ý nghĩa có thể có | Hành động |
|---|---|---|
| Chưa có test đi qua | Thiếu test hoặc dữ liệu chưa đúng | Thiết kế test kích hoạt nhánh |
| Không thể đạt tới | Điều kiện không thể thỏa hoặc mã chết | Xác minh bất biến; loại bỏ mã chết qua quy trình thay đổi phù hợp |
| Ngoài phạm vi | Mã thư viện hoặc thành phần không thuộc mục tiêu | Ghi rõ phạm vi và lý do loại trừ |
| Chỉ chạy một phía | Thiếu nhánh đối diện | Bổ sung test cho kết quả còn lại |
| Điều kiện con chưa đủ giá trị | Nhánh tổng thể đã chạy nhưng điều kiện con bị che khuất | Thiết kế test condition/MC/DC phù hợp |
| Đã chạy nhưng không có assertion | Test thực thi mã nhưng không kiểm tra hành vi | Bổ sung oracle và khẳng định có ý nghĩa |

### 9.1. Vùng chưa bao phủ không phải lúc nào cũng là thiếu test

Một nhánh có thể không thể đạt tới do điều kiện tiền đề, hoặc chỉ tồn tại trên nền tảng không thuộc phạm vi. Cần có bằng chứng và ghi nhận quyết định. Không thêm test giả tạo chỉ để tăng tỷ lệ.

Ngược lại, không loại một nhánh chỉ vì nó hiếm khi chạy. Nếu nhánh liên quan đến từ chối thanh toán, thu hồi quyền hoặc khôi phục dữ liệu, rủi ro có thể cao dù tần suất thấp.

### 9.2. Coverage không đo chất lượng assertion

Một test có thể chạy qua dòng mã và kết thúc mà không xác minh kết quả. Ví dụ, gọi hàm tạo ghi danh nhưng không kiểm tra trạng thái bản ghi, số chỗ, sự kiện hoặc quyền truy cập. Báo cáo coverage có thể tăng nhưng test không phát hiện được lỗi nếu hệ thống trả dữ liệu sai.

Mỗi test cần khẳng định gắn với quy tắc: giá trị trả về, trạng thái, tác dụng phụ, dữ liệu không được thay đổi và lỗi phải được phát ra.

## 10. Liên kết cấu trúc mã với yêu cầu và test case

Kiểm thử hộp trắng xuất phát từ mã, nhưng bộ test vẫn phải truy vết được đến yêu cầu hoặc rủi ro. Nếu chỉ có mã hàm và tỷ lệ coverage, nhóm khó giải thích tại sao một nhánh cần được kiểm tra hoặc liệu test có đang xác minh đúng quy tắc hay không.

Một ma trận truy vết có thể gồm:

| Yêu cầu / quy tắc | Vị trí mã | Cấu trúc cần bao phủ | Test case | Kết quả mong đợi |
|---|---|---|---|---|
| REQ-ENR-01: chỉ tài khoản hoạt động được ghi danh | canEnroll, D1 | Nhánh hoạt động / bị khóa | TC-01, TC-02 | Cho phép tiếp tục / từ chối |
| REQ-ENR-02: chỉ người học được ghi danh | canEnroll, D2 | Nhánh đúng vai trò / sai vai trò | TC-01, TC-03 | Cho phép tiếp tục / từ chối |
| REQ-ENR-03: đăng ký phải mở và còn chỗ | canEnroll, D3 | Điều kiện đăng ký và sức chứa | TC-01, TC-04, TC-05 | Cho phép / từ chối đúng lý do |
| REQ-ENR-04: không giữ chỗ khi bị từ chối | Service ghi danh | Nhánh lỗi và tác dụng phụ | Test tích hợp từ chối | Không tạo reservation |

Khi mã thay đổi, xem xét cả hai hướng:

- Yêu cầu thay đổi: xác định điều kiện, nhánh, dữ liệu và test bị ảnh hưởng.
- Cấu trúc mã thay đổi: xác định thay đổi đó có phản ánh quy tắc mới, mã tái cấu trúc hay nhánh mới cần oracle.

Một nhánh mới không tự động có yêu cầu mới; nhưng cần xác định mục đích và hành vi mong đợi trước khi chấp nhận test chỉ để tăng coverage.

## 11. Kết hợp bao phủ cấu trúc với các kỹ thuật thiết kế test

Bao phủ cấu trúc bổ sung cho các kỹ thuật kiểm thử dựa trên đặc tả:

| Kỹ thuật | Câu hỏi chính | Vai trò khi kết hợp |
|---|---|---|
| Phân lớp tương đương | Nhóm đầu vào nào có hành vi tương tự? | Chọn dữ liệu đại diện để đi qua nhánh |
| Giá trị biên | Hành vi đổi tại ngưỡng nào? | Kích hoạt nhánh ở ngay dưới, tại và trên biên |
| Bảng quyết định | Tổ hợp điều kiện nào dẫn đến hành động nào? | Xác định oracle cho từng nhánh và điều kiện kết hợp |
| Chuyển trạng thái | Sự kiện nào làm trạng thái thay đổi? | Kiểm tra đường đi giữa các trạng thái và nhánh lỗi |
| T-way | Nhiều tham số tương tác thế nào? | Chọn tổ hợp đầu vào có hệ thống để kích hoạt cấu trúc |
| Kiểm thử theo rủi ro | Lỗi nào có hậu quả lớn nhất? | Ưu tiên nhánh, exception và đường đi hiếm nhưng quan trọng |

Ví dụ, coverage cho biết nhánh “sức chứa bằng 0” đã được thực thi. Phân tích giá trị biên giúp chọn 0, 1 và giá trị âm nếu miền cho phép biểu diễn; bảng quyết định xác định khi nào chuyển sang danh sách chờ; kiểm thử trạng thái xác minh reservation không được tạo khi hết chỗ.

## 12. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Xem 100% statement coverage là hệ thống đúng | Có thể chưa kiểm tra nhánh sai hoặc oracle | Kết hợp branch, condition và assertion nghiệp vụ |
| Chỉ tạo test để tăng phần trăm | Test chạy mã nhưng không chứng minh hành vi | Mỗi test cần mục tiêu và kết quả mong đợi |
| Nhầm branch coverage với condition coverage | Bỏ sót giá trị của điều kiện con | Kiểm tra từng điều kiện nguyên tử |
| Bỏ qua short-circuit | Điều kiện có giá trị trong dữ liệu nhưng không được đánh giá | Đọc báo cáo condition/MC/DC và thiết kế test phù hợp |
| Cố bao phủ mọi đường đi có vòng lặp | Số trường hợp không giới hạn | Dùng đường đi độc lập, giới hạn lặp và rủi ro |
| Bỏ qua catch/finally | Không phát hiện lỗi cleanup hoặc bù trừ | Kiểm tra đường đi lỗi có tác động nghiệp vụ |
| Loại nhánh chưa bao phủ mà không có căn cứ | Có thể bỏ sót lỗi hiếm nhưng nghiêm trọng | Ghi rõ lý do không thể đạt hoặc ngoài phạm vi |
| Dùng mock quá rộng | Nhánh thực tế không được chạy hoặc tương tác bị che | Chỉ mock ranh giới cần kiểm soát; kiểm tra tích hợp bổ sung |
| Không truy vết mã với yêu cầu | Khó đánh giá tác động khi yêu cầu hoặc mã đổi | Duy trì ma trận yêu cầu - cấu trúc - test |

## 13. Checklist thiết kế kiểm thử hộp trắng

- [ ] Phạm vi mã và yêu cầu liên quan đã được xác định.
- [ ] Các điểm quyết định, nhánh, vòng lặp và exception đã được liệt kê.
- [ ] Tiêu chí coverage được chọn rõ: statement, branch, condition, MC/DC hoặc path.
- [ ] Dữ liệu có thể kích hoạt từng nhánh đã được xác định.
- [ ] Mỗi test có oracle và assertion có ý nghĩa.
- [ ] Các điều kiện con và short-circuit được xem xét.
- [ ] Vòng lặp được kiểm tra ở trường hợp 0, 1, nhiều và giới hạn phù hợp.
- [ ] Các nhánh catch, finally và đường đi lỗi quan trọng được kiểm tra.
- [ ] Đường đi không thể đạt tới có căn cứ và được ghi nhận.
- [ ] Báo cáo coverage được đọc ở mức câu lệnh/nhánh, không chỉ phần trăm tổng.
- [ ] Tác dụng phụ và trạng thái cuối được xác minh khi có liên quan.
- [ ] Test case truy vết được đến yêu cầu, quy tắc hoặc rủi ro.
- [ ] Coverage được báo cáo riêng với kết quả PASS/FAIL.

## Kết luận

Thiết kế hộp trắng từ cấu trúc điều khiển bắt đầu bằng việc đọc mã, xác định điểm quyết định, điều kiện con, vòng lặp và đường đi lỗi. Bao phủ câu lệnh cho biết câu lệnh nào đã chạy; bao phủ nhánh kiểm tra các hướng quyết định; bao phủ điều kiện và MC/DC xem xét ảnh hưởng của từng điều kiện; bao phủ đường đi và vòng lặp mở rộng phân tích sang chuỗi thực thi. Không một tiêu chí nào tự chứng minh yêu cầu đã được đáp ứng. Hãy kết hợp báo cáo cấu trúc với dữ liệu biên, bảng quyết định, trạng thái, assertion và truy vết để mỗi test vừa thực thi đúng phần mã cần kiểm tra vừa chứng minh được hành vi nghiệp vụ.
