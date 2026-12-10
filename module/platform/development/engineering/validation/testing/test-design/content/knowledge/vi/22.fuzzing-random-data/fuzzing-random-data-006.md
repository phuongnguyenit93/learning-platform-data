# Giới hạn kích thước, độ sâu và thời gian xử lý một đầu vào kiểm thử

Fuzzing và kiểm thử bằng dữ liệu ngẫu nhiên có thể khám phá những trường hợp mà test ví dụ cố định khó bao phủ: chuỗi rất dài, cấu trúc lồng sâu, collection lớn, dữ liệu thiếu hoặc sai định dạng và tổ hợp giá trị bất thường. Tuy nhiên, một đầu vào kiểm thử có thể tiêu tốn quá nhiều bộ nhớ, CPU, thời gian hoặc tài nguyên phụ trợ. Nếu không đặt giới hạn, một test có thể làm treo tiến trình, làm cạn tài nguyên của môi trường CI hoặc khiến cả chiến dịch fuzzing chỉ tập trung vào một đầu vào quá lớn.

Vì vậy, thiết kế test cần xác định ngân sách cho từng đầu vào: **kích thước tối đa, độ sâu cấu trúc, thời gian xử lý và tài nguyên được phép sử dụng**. Các giới hạn phải phản ánh hợp đồng sản phẩm và mục tiêu kiểm thử. Giới hạn quá thấp có thể che giấu lỗi ở đầu vào lớn nhưng hợp lệ; giới hạn quá cao có thể làm test chậm, không ổn định hoặc gây ảnh hưởng đến môi trường.

Trong phạm vi `VALIDATION_TESTING_TEST_DESIGN`, bài học này hướng dẫn chuyển yêu cầu về kích thước, độ sâu và thời gian thành test condition, test data và expected result có thể truy vết. Nội dung bao gồm cách chọn đơn vị đo, thiết kế giá trị biên, kiểm tra dữ liệu lồng nhau, đặt timeout, kiểm soát CPU/bộ nhớ, phân bổ ngân sách cho chiến dịch fuzzing và phân biệt lỗi sản phẩm với việc test vượt quá ngân sách.

## 1. Vì sao một đầu vào kiểm thử cần có giới hạn?

Một đầu vào có thể nhỏ về số ký tự nhưng lớn về cấu trúc hoặc chi phí xử lý. Ví dụ:

- Một chuỗi dài hàng triệu ký tự có thể làm tăng bộ nhớ khi parse hoặc tạo bản sao.
- Một tài liệu JSON có nhiều cấp lồng nhau có thể làm tăng độ sâu đệ quy.
- Một mảng có rất nhiều phần tử có thể làm tăng thời gian xử lý tuyến tính hoặc bộ nhớ lưu kết quả.
- Một biểu thức chính quy có thể có thời gian xử lý tăng mạnh với chuỗi được thiết kế đặc biệt.
- Một tệp nén nhỏ có thể giải nén thành lượng dữ liệu lớn.
- Một cấu trúc đồ thị có chu trình hoặc nhiều đường đi có thể làm thuật toán duyệt lặp lại cùng nút.
- Một parser có thể dành thời gian dài cho đầu vào gần đúng cú pháp nhưng kết thúc ở nhánh xử lý lỗi phức tạp.

Giới hạn giúp bảo đảm test có thể kết thúc, lặp lại và cung cấp tín hiệu có ích. Chúng cũng là một phần của yêu cầu phi chức năng như giới hạn payload API, độ sâu tài liệu, timeout xử lý hoặc mức tiêu thụ tài nguyên.

### Mục tiêu của việc đặt giới hạn

1. **Bảo vệ môi trường kiểm thử:** tránh một đầu vào làm cạn bộ nhớ, CPU, dung lượng đĩa hoặc số kết nối.
2. **Kiểm tra hợp đồng:** xác minh hệ thống chấp nhận đầu vào trong giới hạn và từ chối hoặc xử lý đúng đầu vào vượt giới hạn.
3. **Tạo test có thể tái hiện:** cùng một dữ liệu, cấu hình và ngân sách phải cho kết quả có thể giải thích.
4. **Phân bổ thời gian hợp lý:** một đầu vào không chiếm hết thời gian chiến dịch.
5. **Tìm lỗi hiệu quả:** tập trung khám phá nhiều lớp dữ liệu và nhiều đường đi thay vì chỉ tạo đầu vào lớn.
6. **Đánh giá khả năng chống cạn tài nguyên:** kiểm tra hệ thống có từ chối sớm, giải phóng tài nguyên và giữ trạng thái an toàn khi vượt giới hạn hay không.

Giới hạn không phải là cách làm cho test bỏ qua trường hợp khó. Chúng xác định phạm vi một đầu vào được phép sử dụng và cho phép thiết kế các test riêng tại biên, ngoài biên và trong điều kiện tài nguyên được kiểm soát.

## 2. Phân biệt giới hạn sản phẩm và giới hạn của chiến dịch kiểm thử

Hai loại giới hạn này có mục đích khác nhau và không nên dùng thay thế cho nhau.

**Giới hạn sản phẩm** là quy tắc hoặc hợp đồng mà hệ thống phải thực thi. Ví dụ API chỉ chấp nhận payload tối đa 1 MiB, tài liệu có độ sâu tối đa 64 cấp hoặc một yêu cầu phải hoàn tất trong SLA đã công bố.

**Giới hạn kiểm thử** là ngân sách mà harness, test runner hoặc chiến dịch fuzzing áp dụng để bảo vệ môi trường và kiểm soát chi phí. Ví dụ mỗi lần chạy fuzz target có tối đa 2 giây CPU hoặc mỗi test property chỉ tạo collection đến một kích thước nhất định.

| Khía cạnh | Giới hạn sản phẩm | Giới hạn kiểm thử |
|---|---|---|
| Nguồn | Yêu cầu, hợp đồng API, SLA, quy tắc nghiệp vụ | Kế hoạch test, năng lực môi trường, cấu hình runner |
| Đối tượng | Hành vi mà phần mềm phải bảo đảm | Chi phí của một test hoặc chiến dịch |
| Kết quả vượt giới hạn | Từ chối, trả lỗi, cắt theo hợp đồng hoặc xử lý có kiểm soát | Dừng test, loại đầu vào khỏi lượt chạy hoặc đánh dấu timeout của harness |
| Cách xác minh | Assertion về phản hồi, trạng thái và tài nguyên của SUT | Kết quả runner, thời gian, bộ nhớ và lý do dừng |
| Thay đổi | Cần thay đổi yêu cầu hoặc hợp đồng đã phê duyệt | Có thể điều chỉnh theo loại test và môi trường |

Ví dụ, API quy định payload tối đa 2 MiB. Test fuzzing có thể đặt kích thước đầu vào tối đa 2,5 MiB để tạo cả trường hợp hợp lệ và vượt giới hạn. Nếu harness chỉ cho phép 512 KiB, chiến dịch đó không thể kiểm tra đầy đủ biên 2 MiB. Ngược lại, nếu harness cho phép tệp 100 MiB trong khi API chỉ hỗ trợ 2 MiB, phần lớn ngân sách có thể bị lãng phí vào dữ liệu ngoài hợp đồng.

### Ghi riêng hai bộ giới hạn

Trong test case, ghi rõ:

- Giới hạn sản phẩm được kiểm tra.
- Giới hạn sinh dữ liệu của generator.
- Giới hạn thực thi của harness.
- Giới hạn tổng của chiến dịch.

Khi một test dừng do timeout harness, không được tự kết luận SUT vi phạm SLA. Cần xác định timeout nào đã hết và đo thời gian thực tế của SUT theo đúng đồng hồ, điều kiện và môi trường đã thỏa thuận.

## 3. Chọn đơn vị đo kích thước đầu vào

“Kích thước” không có một đơn vị chung cho mọi loại dữ liệu. Hãy chọn đại lượng phản ánh chi phí hoặc giới hạn của hệ thống.

| Loại đầu vào | Đơn vị có thể dùng | Điều cần lưu ý |
|---|---|---|
| Tệp hoặc payload truyền qua mạng | Byte | Phải xác định byte trước hay sau giải nén, trước hay sau mã hóa |
| Chuỗi Unicode | Byte UTF-8, code point hoặc đơn vị UTF-16 | Số ký tự hiển thị không nhất thiết bằng số byte |
| JSON/XML | Byte, số token, số node, số thuộc tính | Cùng số byte có thể có số node và chi phí parse khác nhau |
| Collection | Số phần tử | Kích thước mỗi phần tử cũng ảnh hưởng chi phí |
| Mảng nhị phân | Số byte hoặc số phần tử | Cần xét bản sao và bộ đệm trung gian |
| Đồ thị | Số đỉnh, số cạnh, độ sâu và số đường đi | Số đỉnh không phản ánh đầy đủ độ phức tạp duyệt |
| Cấu trúc đệ quy | Độ sâu và tổng số node | Độ sâu lớn và độ rộng lớn là hai rủi ro khác nhau |
| Truy vấn hoặc biểu thức | Số token, độ dài, số toán tử hoặc số nhánh | Có thể có chi phí tăng phi tuyến |

Không nên dùng số ký tự làm đại diện duy nhất cho kích thước chuỗi nếu hệ thống giới hạn theo byte. Ví dụ một ký tự ASCII thường chiếm một byte UTF-8, trong khi một ký tự ngoài ASCII có thể chiếm nhiều byte. Với Java, `String.length()` đếm đơn vị UTF-16 code unit, không phải byte UTF-8 hay số Unicode code point.

### Byte, ký tự và code point trong Java

```java
import java.nio.charset.StandardCharsets;

String value = "A\u00E9\uD83D\uDE80";

int utf16Units = value.length();
int codePoints = value.codePointCount(0, value.length());
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
```

Ba đại lượng có thể khác nhau. Nếu API nhận JSON qua HTTP và giới hạn theo byte, test nên tính kích thước sau khi mã hóa đúng charset và theo đúng tầng mà hợp đồng quy định.

### Kích thước trước và sau giải nén

Với tệp nén hoặc nội dung được mã hóa, cần phân biệt:

- Kích thước dữ liệu nhận được.
- Kích thước sau giải nén hoặc giải mã.
- Số phần tử sau parse.
- Bộ nhớ tạm được cấp trong quá trình xử lý.

Một tệp nhỏ có thể mở rộng thành dữ liệu rất lớn. Nếu sản phẩm có hỗ trợ giải nén, giới hạn chỉ áp dụng cho kích thước tệp đầu vào là chưa đủ. Cần kiểm tra giới hạn dữ liệu sau giải nén, tỷ lệ mở rộng hoặc tổng số byte được tạo ra theo chính sách của hệ thống.

## 4. Thiết kế giá trị biên cho kích thước

Nếu hợp đồng quy định kích thước tối đa là `L`, các trường hợp quan trọng gồm:

\[
L-1,\quad L,\quad L+1
\]

Ngoài ra, tùy kiểu dữ liệu, cần kiểm tra 0, 1, kích thước rỗng và các giá trị rất nhỏ. Với giới hạn tối thiểu `M`, kiểm tra `M-1`, `M`, `M+1` nếu miền dữ liệu cho phép hoặc cần xác minh từ chối.

Ví dụ API chấp nhận payload tối đa 1.048.576 byte:

| Test | Kích thước payload | Kỳ vọng |
|---|---:|---|
| SIZE-00 | 0 byte | Xử lý theo hợp đồng payload rỗng |
| SIZE-01 | 1 byte | Chấp nhận hoặc từ chối theo schema, không do giới hạn kích thước |
| SIZE-BELOW | 1.048.575 byte | Không bị từ chối vì vượt giới hạn |
| SIZE-AT | 1.048.576 byte | Được xử lý đúng tại giới hạn |
| SIZE-OVER | 1.048.577 byte | Từ chối hoặc xử lý theo chính sách vượt giới hạn |

Payload có đúng kích thước nhưng sai cú pháp vẫn có thể bị từ chối vì lỗi định dạng. Khi kiểm tra giới hạn kích thước, cần dùng nội dung hợp lệ hoặc giữ các yếu tố khác cố định để biết kết quả từ chối có đúng nguyên nhân.

### Đừng chỉ kiểm tra byte tổng

Hai payload cùng kích thước có thể có cấu trúc rất khác nhau. Một payload chứa một chuỗi dài; payload khác chứa hàng nghìn node nhỏ. Nếu chi phí parse phụ thuộc số node, chỉ kiểm tra tổng byte không đủ.

Nên thiết kế các test có cùng kích thước gần tương đương nhưng phân bố cấu trúc khác nhau:

- Một trường rất dài.
- Nhiều trường ngắn.
- Nhiều phần tử trong một mảng.
- Một số ít phần tử nhưng mỗi phần tử lồng sâu.
- Nhiều node và nhiều thuộc tính nhỏ.

Các test này giúp xác định giới hạn nào thực sự bảo vệ đường xử lý và tránh bỏ sót một loại đầu vào gây chi phí cao.

## 5. Độ sâu, độ rộng và tổng số node

Với dữ liệu có cấu trúc, kích thước tổng và độ sâu không thể thay thế cho nhau.

- **Độ sâu (*depth*):** số cấp lồng nhau từ gốc tới node sâu nhất.
- **Độ rộng (*width*):** số node con hoặc phần tử tại một cấp.
- **Tổng số node:** số đối tượng hoặc phần tử trong toàn cấu trúc.
- **Số cạnh:** số liên kết giữa các node trong đồ thị.
- **Độ dài đường đi:** số bước trong một đường đi hoặc chuỗi tham chiếu.

Ví dụ, một mảng có 10.000 phần tử nguyên thủy có độ sâu nhỏ nhưng độ rộng lớn. Một object lồng nhau 1.000 cấp có độ rộng nhỏ nhưng độ sâu lớn. Một cây cân bằng có thể có độ sâu thấp nhưng tổng node lớn. Các hình dạng này tạo áp lực khác nhau lên parser, bộ nhớ, đệ quy và thuật toán duyệt.

### Ví dụ cấu trúc JSON

```json
{
  "name": "root",
  "child": {
    "name": "level-2",
    "child": {
      "name": "level-3",
      "child": null
    }
  }
}
```

Độ sâu có thể được tính theo số object từ gốc tới node lá, hoặc theo số cạnh giữa chúng. Hai quy ước cho kết quả lệch nhau một đơn vị. Đặc tả và test phải thống nhất cách đếm.

### Định nghĩa cách đếm độ sâu

Ghi rõ:

1. Node gốc có độ sâu 0 hay 1?
2. Mảng có tính là một cấp hay chỉ từng phần tử mới là cấp?
3. Object lồng trong mảng và mảng lồng trong object được tính ra sao?
4. Tham chiếu tới cùng một node có làm tăng độ sâu không?
5. Chu trình trong đồ thị được phát hiện và xử lý thế nào?

Nếu không thống nhất, test tại đúng giới hạn có thể đưa ra kết luận trái ngược giữa parser, validator và báo cáo kiểm thử.

## 6. Kiểm tra giới hạn độ sâu

Giả sử hợp đồng cho phép tối đa `D` cấp lồng nhau. Tạo các cấu trúc có độ sâu `D-1`, `D` và `D+1`, đồng thời giữ độ rộng và kích thước tổng ở mức nhỏ để cô lập biến đang kiểm tra.

| Test | Độ sâu | Kỳ vọng |
|---|---:|---|
| DEPTH-BELOW | `D-1` | Được chấp nhận nếu các điều kiện khác hợp lệ |
| DEPTH-AT | `D` | Được chấp nhận đúng giới hạn |
| DEPTH-OVER | `D+1` | Bị từ chối có kiểm soát hoặc xử lý theo hợp đồng |

Nếu giới hạn là 0 hoặc 1, cần điều chỉnh tập giá trị để không tạo số âm hoặc cấu trúc không thể biểu diễn. Không nên mặc định mọi hệ thống đều đếm root giống nhau.

### Tạo cấu trúc lồng nhau có kiểm soát

Ví dụ Java tạo object liên kết một chiều với độ sâu xác định:

```java
final class Node {
    final Node child;

    Node(Node child) {
        this.child = child;
    }
}

static Node nestedNode(int levels) {
    Node node = null;
    for (int i = 0; i < levels; i++) {
        node = new Node(node);
    }
    return node;
}
```

Hàm này tạo chuỗi node có thể dùng để kiểm tra thuật toán duyệt hoặc serializer. Cần ghi rõ `levels` đang đếm số node, còn độ sâu theo quy ước root có thể là `levels` hoặc `levels - 1`.

### Độ sâu lớn không đồng nghĩa với lỗi

Nếu hệ thống từ chối dữ liệu vượt giới hạn, expected result là phản hồi có kiểm soát, không phải crash hoặc `StackOverflowError` không được xử lý. Nếu sản phẩm cho phép độ sâu lớn, test cần xác minh hệ thống hoàn tất trong ngân sách tài nguyên và giữ đúng dữ liệu.

## 7. Kiểm tra độ rộng và tổng số node

Một cấu trúc nông vẫn có thể chứa rất nhiều phần tử. Ví dụ JSON object có hàng chục nghìn thuộc tính hoặc mảng lớn gồm nhiều object nhỏ.

Giả sử API giới hạn tổng số item là `N`:

- `N-1`: ngay dưới giới hạn.
- `N`: đúng giới hạn.
- `N+1`: vượt giới hạn.

Nếu giới hạn áp dụng cho mỗi collection thay vì toàn tài liệu, cần test cả hai cách phân bố:

- Một collection vượt giới hạn.
- Nhiều collection nhỏ, tổng cộng vượt giới hạn toàn tài liệu.

### Phân biệt giới hạn mỗi node với giới hạn toàn cấu trúc

Ví dụ hệ thống có thể cho phép tối đa 100 phần tử trong mỗi mảng nhưng tối đa 1.000 node trên toàn tài liệu. Một tài liệu gồm 20 mảng, mỗi mảng 60 phần tử, không vượt giới hạn từng mảng nhưng có thể vượt giới hạn tổng.

Test cần xác định chính xác bộ đếm được duy trì ở phạm vi nào:

- Mỗi collection.
- Mỗi object.
- Mỗi tài liệu.
- Mỗi yêu cầu hoặc phiên xử lý.
- Toàn bộ chiến dịch hoặc tenant nếu có giới hạn chia sẻ.

### Cùng số node, khác hình dạng

Để đánh giá thuật toán, tạo ít nhất hai hình dạng có tổng node tương tự:

- Cây rộng và nông.
- Cây hẹp và sâu.

Nếu chi phí hoặc hành vi khác biệt mạnh, có thể cần giới hạn cả tổng node và độ sâu. Không nên chỉ đặt một giới hạn chung rồi giả định nó bảo vệ mọi hình dạng dữ liệu.

## 8. Cấu trúc đệ quy, chu trình và tham chiếu lặp

Không phải mọi dữ liệu có liên kết đều là cây. Một đồ thị có thể chứa:

- Nhiều node cùng tham chiếu tới một node chung.
- Chu trình trực tiếp hoặc gián tiếp.
- Self-reference, tức node tham chiếu tới chính nó.
- Đường đi dài nhưng tổng số node nhỏ.
- Nhiều đường đi tới cùng một node.

Nếu thuật toán giả định cấu trúc là cây nhưng đầu vào thực tế là đồ thị, nó có thể duyệt lặp vô hạn hoặc xử lý node nhiều lần. Giới hạn độ sâu không tự giải quyết được chu trình nếu không có tập `visited` hoặc chính sách phát hiện vòng lặp.

### Test condition cho đồ thị

1. Đồ thị rỗng.
2. Một node không có cạnh.
3. Một đường thẳng gồm nhiều node.
4. Một node gốc có nhiều node con.
5. Hai nhánh tham chiếu cùng một node.
6. Chu trình gồm hai hoặc nhiều node.
7. Self-reference nếu kiểu dữ liệu cho phép.
8. Đồ thị có tổng node đúng và vượt giới hạn.

Expected result cần nêu rõ hệ thống từ chối chu trình, bỏ qua node đã thăm, giữ nguyên tham chiếu hay áp dụng chính sách khác. Không tự giả định parser hoặc serializer có thể xử lý mọi đồ thị.

### Đệ quy và StackOverflowError

Thuật toán đệ quy có thể dùng call stack theo độ sâu. Khi đầu vào quá sâu, lỗi có thể xảy ra trước khi logic giới hạn được thực thi nếu kiểm tra độ sâu quá muộn. Một test nên xác minh giới hạn được kiểm tra đủ sớm để trả lỗi nghiệp vụ có kiểm soát.

Nếu ứng dụng chủ động hỗ trợ cấu trúc sâu, có thể cần thuật toán lặp với stack/queue tường minh thay cho đệ quy. Test cần đánh giá hành vi và tài nguyên theo yêu cầu, không áp đặt cách triển khai.

## 9. Kích thước và độ sâu cần được kiểm tra cùng nhau

Một đầu vào có thể vừa lớn vừa sâu. Khi chỉ thay đổi một đại lượng, ta dễ xác định nguyên nhân; khi kết hợp nhiều đại lượng, ta kiểm tra khả năng tương tác và giới hạn tổng.

Ví dụ với hai yếu tố:

- Kích thước: nhỏ, gần giới hạn, vượt giới hạn.
- Độ sâu: nông, gần giới hạn, vượt giới hạn.

Không nhất thiết kiểm tra mọi tổ hợp nếu có nhiều yếu tố. Có thể chọn:

- Test riêng cho từng giới hạn để cô lập nguyên nhân.
- Test cả kích thước lớn và độ sâu lớn trong phạm vi hợp lệ.
- Test vượt một giới hạn trong khi các giới hạn khác ở mức bình thường.
- Test vượt đồng thời nhiều giới hạn để xác định thứ tự từ chối và tính ổn định.

Nếu hệ thống có nhiều lớp giới hạn, expected result nên xác định lỗi nào có ưu tiên. Ví dụ payload vừa vượt byte tối đa vừa vượt độ sâu; API có thể từ chối ở tầng đọc request trước khi parse, vì vậy không thể mong đợi lỗi độ sâu.

### Ma trận kiểm tra hai yếu tố

| Kích thước | Độ sâu | Mục tiêu |
|---|---|---|
| Nhỏ | Nông | Baseline hợp lệ |
| Gần giới hạn | Nông | Kiểm tra giới hạn byte/element |
| Nhỏ | Gần giới hạn | Kiểm tra giới hạn depth |
| Gần giới hạn | Gần giới hạn | Kiểm tra tương tác trong miền hợp lệ |
| Vượt kích thước | Nông | Từ chối do kích thước |
| Nhỏ | Vượt độ sâu | Từ chối do độ sâu |
| Vượt cả hai | Vượt cả hai | Kiểm tra ưu tiên và từ chối sớm |

## 10. Giới hạn thời gian cho một đầu vào

Thời gian xử lý một đầu vào là đại lượng quan trọng với fuzzing và test dữ liệu ngẫu nhiên. Một đầu vào có thể khiến parser, thuật toán hoặc biểu thức xử lý rất lâu dù kích thước không lớn.

Phải phân biệt:

- **Thời gian tường (*wall-clock time*):** thời gian thực từ lúc bắt đầu tới lúc kết thúc, bao gồm chờ I/O và scheduling.
- **Thời gian CPU:** thời gian CPU được dùng để thực thi.
- **Thời gian chờ:** thời gian đợi mạng, khóa, queue hoặc dịch vụ khác.
- **Deadline nghiệp vụ:** mốc hoàn tất mà hợp đồng sản phẩm quy định.
- **Timeout của test harness:** ngưỡng để runner dừng hoặc đánh dấu một lần chạy quá lâu.

Một test timeout không tự chứng minh hệ thống vi phạm deadline. Nếu máy CI quá tải, wall-clock time có thể tăng trong khi CPU time thấp. Ngược lại, một thuật toán tiêu thụ CPU liên tục có thể gây timeout dù không chờ I/O.

### Xác định ngân sách thời gian

Ngân sách thời gian cần dựa trên:

1. SLA hoặc yêu cầu độ trễ nếu có.
2. Thời gian nền của thao tác với dữ liệu đại diện.
3. Độ biến động của môi trường test.
4. Mức độ rủi ro của thao tác.
5. Số lần lặp trong property test hoặc fuzzing campaign.
6. Tổng thời gian cho phép của job CI.

Không đặt timeout quá sát thời gian trung bình. Nên xác định ngưỡng theo tiêu chí đã thống nhất và có khoảng dung sai cho môi trường. Với test hiệu năng, cần thiết kế phép đo riêng, kiểm soát máy chạy và phân tích phân phối độ trễ thay vì dùng timeout đơn lẻ.

### Kiểm tra thời gian tại biên

Nếu deadline là `T`, có thể kiểm tra:

- Hoàn tất rõ ràng trước `T`.
- Hoàn tất sát `T` trong sai số đo được chấp nhận.
- Vượt `T`.
- Không có tiến triển và phải bị timeout.
- Bị hủy trước deadline.

Không nên tạo test yêu cầu chính xác đến một mili giây nếu môi trường không bảo đảm độ chính xác đó. Thay vào đó, dùng clock/scheduler giả lập hoặc khoảng thời gian có dung sai được định nghĩa.

## 11. Timeout, cancellation và dừng tiến trình

Timeout có thể được áp dụng ở nhiều lớp:

- Timeout của một lời gọi hàm hoặc thao tác.
- Timeout của một test case.
- Timeout của một test worker hoặc forked JVM.
- Timeout của một lần chạy fuzz input.
- Timeout của toàn chiến dịch fuzzing.
- Timeout của job CI.

Các lớp này có thể lồng nhau. Ví dụ một test case chạy 500 đầu vào; mỗi đầu vào có timeout riêng 100 ms; toàn test có timeout 60 giây. Nếu một đầu vào treo, runner cần dừng hoặc cô lập đúng lần chạy đó mà không làm mất toàn bộ kết quả đã thu thập.

### Timeout không phải lúc nào cũng dừng được tác vụ

Một số cơ chế timeout chỉ ngừng chờ và báo lỗi, trong khi thread hoặc tiến trình con vẫn tiếp tục chạy. Nếu tác vụ không phản hồi interruption, test có thể để lại tiến trình tiêu thụ CPU hoặc giữ tài nguyên.

Thiết kế harness cần xác định:

- Có thể hủy tác vụ bằng cancellation token hoặc interruption không?
- Nếu không thể hủy an toàn, có cần chạy mỗi input trong tiến trình riêng không?
- Khi timeout, tiến trình có bị terminate và tài nguyên được thu hồi không?
- Dữ liệu tạm và trạng thái ngoài có được dọn dẹp không?
- Timeout được phân loại là lỗi SUT, lỗi môi trường hay timeout của harness?

### Ví dụ kiểm tra timeout ở mức test

Với JUnit, có thể đặt giới hạn thời gian cho một test hoặc một đoạn thực thi. Tuy nhiên, cơ chế timeout và cách xử lý thread phụ thuộc API JUnit và cấu hình. Với tác vụ có thể treo hoặc không phản hồi interruption, cô lập bằng tiến trình riêng có thể đáng tin cậy hơn.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.util.concurrent.TimeUnit;

class ParserBudgetTest {

    @Test
    @Timeout(value = 2, unit = TimeUnit.SECONDS)
    void parserCompletesWithinTestBudget() {
        byte[] input = createBoundedInput();
        parse(input);
    }

    private byte[] createBoundedInput() {
        return new byte[] { '{', '}', '\n' };
    }

    private void parse(byte[] input) {
        // Gọi parser của sản phẩm và kiểm tra kết quả theo hợp đồng.
    }
}
```

Hai giây chỉ là giá trị minh họa, không phải SLA khuyến nghị. Test thực tế cần dùng kích thước đầu vào đại diện, đồng hồ và môi trường phù hợp; đồng thời xác minh timeout thực sự dừng công việc nếu đó là yêu cầu của harness.

## 12. Ngân sách CPU, bộ nhớ và tài nguyên khác

Kích thước, độ sâu và thời gian thường liên quan trực tiếp tới tài nguyên. Một đầu vào có thể không vượt số byte nhưng vẫn làm tăng allocation, số đối tượng, số phép so sánh hoặc số lần gọi đệ quy.

Các ngân sách có thể cần theo dõi:

- CPU time hoặc số bước xử lý.
- Heap memory và peak allocation.
- Stack depth hoặc stack usage.
- Dung lượng tệp tạm và số file tạo ra.
- Số socket, kết nối hoặc request tới phụ thuộc ngoài.
- Số thread, task hoặc coroutine được tạo.
- Số truy vấn database và tổng thời gian truy vấn.
- Tổng số byte đọc/ghi.

Không phải test nào cũng cần đo tất cả. Chọn những tài nguyên có liên quan tới rủi ro và hợp đồng. Ví dụ parser tài liệu cần quan tâm heap, depth và CPU; bộ xử lý archive cần quan tâm byte sau giải nén, số entry và thời gian; API cần quan tâm payload, request rate và số kết nối.

### Đo tài nguyên một cách có thể giải thích

- Dùng môi trường cô lập hoặc giới hạn tài nguyên của container/worker.
- Ghi phiên bản JVM, heap limit, số CPU và cấu hình GC.
- Phân biệt heap đã cấp, heap đang dùng và peak memory nếu công cụ đo được.
- Không so sánh thời gian giữa hai máy khác cấu hình mà không chuẩn hóa.
- Tránh assertion quá chính xác với các phép đo có biến động lớn.
- Lưu log hoặc metrics khi vượt ngân sách để xác định tài nguyên nào bị cạn.

### Hạn chế tác động của một đầu vào xấu

Với fuzzing không tin cậy, nên chạy worker trong môi trường có giới hạn CPU, bộ nhớ, thời gian, quyền truy cập mạng và filesystem phù hợp. Nếu target crash hoặc treo, worker có thể bị dừng mà không làm hỏng máy chạy toàn bộ chiến dịch.

## 13. Ngân sách cho một lần chạy và cho toàn chiến dịch

Một đầu vào có thể nằm trong giới hạn riêng nhưng tổng chiến dịch vẫn vượt ngân sách. Cần phân biệt:

- **Per-input budget:** ngân sách tối đa cho một đầu vào.
- **Per-test budget:** ngân sách cho một test case hoặc một property.
- **Worker budget:** ngân sách cho một tiến trình fuzzing.
- **Campaign budget:** tổng thời gian hoặc tài nguyên của chiến dịch.
- **CI job budget:** giới hạn của toàn bộ job hoặc pipeline.

Ví dụ chiến dịch chạy trong 10 phút với 4 worker. Nếu mỗi input được phép tối đa 1 giây, không có nghĩa mỗi worker chỉ được xử lý 10 input. Harness thường cần timeout ngắn hơn nhiều cho một input để có thể khám phá nhiều trường hợp, nhưng giá trị phải dựa trên thời gian nền và mục tiêu test.

### Phân bổ ngân sách

Một kế hoạch có thể ghi:

| Cấp | Ngân sách ví dụ | Mục đích |
|---|---:|---|
| Một input | 100 ms CPU | Dừng input có chi phí bất thường |
| Một test | 30 giây wall-clock | Giới hạn property hoặc test case |
| Một worker | 512 MiB memory | Cô lập tiêu thụ bộ nhớ |
| Một campaign | 10 phút | Kiểm soát thời gian khám phá |
| CI job | Theo pipeline | Giữ tổng thời gian phản hồi trong ngân sách |

Các con số chỉ minh họa. Hãy đo thời gian nền, kích thước dữ liệu, chi phí môi trường và chọn giới hạn phù hợp. Không nên sao chép chúng thành cấu hình mặc định cho sản phẩm.

### Tránh để một input chiếm ngân sách chiến dịch

Nếu một đầu vào luôn chạy gần hết timeout, nó có thể làm giảm số đầu vào được thử. Cần xem xét:

- Giảm kích thước tối đa của generator trong chiến dịch nhanh.
- Tách test stress hoặc hiệu năng sang job riêng.
- Dùng timeout theo loại target hoặc lớp đầu vào.
- Dừng và lưu phản ví dụ khi phát hiện timeout.
- Phân bổ worker để một target chậm không chặn toàn bộ campaign.

Không nên loại bỏ hoàn toàn dữ liệu lớn. Hãy dành một phần ngân sách riêng cho test biên kích thước và test hiệu năng có kiểm soát.

## 14. Tạo dữ liệu ngẫu nhiên có giới hạn

Generator cần kiểm soát kích thước, độ sâu và phân bố dữ liệu. Nếu chỉ sinh ngẫu nhiên từng trường độc lập, có thể vô tình tạo object graph quá lớn hoặc hiếm khi chạm giá trị biên.

### Giới hạn kích thước collection

Khi sinh danh sách, hãy giới hạn số phần tử và kích thước từng phần tử. Tổng kích thước có thể xấp xỉ tích của số phần tử và kích thước trung bình, nhưng trong thực tế còn có overhead object, reference và bản sao.

Ví dụ pseudocode:

```text
generator:
  item_count: 0..MAX_ITEMS
  item_size: 0..MAX_ITEM_BYTES
  total_encoded_bytes <= MAX_PAYLOAD_BYTES
```

Điều kiện tổng byte có thể cần generator có nhận thức về ngân sách còn lại. Nếu sinh xong rồi mới lọc các payload quá lớn, phần lớn mẫu có thể bị loại và chiến dịch kém hiệu quả.

### Giới hạn độ sâu cấu trúc đệ quy

Khi sinh cây hoặc object lồng nhau, truyền `remainingDepth` vào generator con. Khi đạt 0, chỉ sinh node lá hoặc giá trị không có child.

```java
Node generateNode(int remainingDepth) {
    if (remainingDepth <= 0) {
        return new Node(null);
    }
    return new Node(generateNode(remainingDepth - 1));
}
```

Đây là ví dụ cây một nhánh. Với cây nhiều nhánh, phải giới hạn thêm tổng node hoặc số con mỗi node; chỉ giới hạn depth vẫn có thể sinh số node tăng rất nhanh.

### Phân bố dữ liệu có chủ đích

Một chiến dịch hữu ích nên sinh nhiều nhóm:

- Dữ liệu nhỏ và phổ biến.
- Dữ liệu rỗng hoặc tối thiểu.
- Dữ liệu sát giới hạn.
- Dữ liệu lớn nhưng hợp lệ.
- Dữ liệu vượt giới hạn.
- Dữ liệu sâu, rộng hoặc có cấu trúc bất thường.
- Dữ liệu malformed và bị cắt cụt.

Nếu mọi lần chạy chỉ tạo dữ liệu nhỏ, lỗi ở biên sẽ khó xuất hiện. Nếu mọi lần chạy đều tạo dữ liệu tối đa, chiến dịch có thể chậm và bỏ sót nhiều lớp đầu vào khác.

## 15. Thiết kế corpus và seed cho fuzzing

Corpus là tập đầu vào ban đầu hoặc các đầu vào được lưu để fuzzing biến đổi và khám phá thêm. Corpus tốt giúp chiến dịch bắt đầu từ nhiều cấu trúc có ý nghĩa.

### Chọn corpus theo kích thước và cấu trúc

Nên có:

- Một vài đầu vào nhỏ nhất hợp lệ.
- Đầu vào đại diện cho các loại cấu trúc.
- Đầu vào có độ sâu gần giới hạn.
- Đầu vào có số phần tử gần giới hạn.
- Đầu vào chứa chuỗi Unicode và byte đa dạng nếu có liên quan.
- Đầu vào malformed có thể kiểm tra đường xử lý lỗi.
- Các phản ví dụ đã tìm được và được phép dùng làm regression seed.

Không nên chỉ đưa vào corpus những tệp lớn. Corpus đa dạng về cấu trúc thường hữu ích hơn một tập nhiều bản sao gần giống nhau.

### Seed và khả năng tái hiện

Lưu seed hoặc cách replay theo công cụ sử dụng. Ngoài seed, cần lưu:

- Phiên bản target và mã nguồn.
- Phiên bản engine fuzzing và cấu hình.
- Kích thước, độ sâu, timeout và giới hạn tài nguyên.
- Input phản ví dụ hoặc đường dẫn artifact.
- Thông tin môi trường và lý do dừng.

Seed chỉ tái hiện được khi generator, phiên bản, cấu hình và cách thực thi đủ tương đồng. Nếu có thể, hãy lưu chính byte đầu vào gây lỗi để tạo test hồi quy cố định.

### Không để corpus vượt ngân sách vô tình

Kiểm tra corpus đầu vào trước khi chạy:

- Kích thước byte từng file.
- Tổng dung lượng corpus.
- Độ sâu và số node nếu có parser phân tích an toàn.
- Định dạng và loại dữ liệu.
- Trùng lặp hoặc các tệp gần giống không tạo thêm giá trị khám phá.

Nếu corpus có file vượt giới hạn test, hãy phân loại nó thành bộ stress riêng thay vì để chiến dịch thông thường liên tục bị timeout.

## 16. Kiểm thử parser và bộ giải mã

Parser và decoder thường nhận dữ liệu không tin cậy, nên giới hạn cần được áp dụng trước và trong khi parse.

Các đại lượng quan trọng:

- Số byte đầu vào.
- Số token hoặc phần tử được tạo.
- Độ sâu lồng nhau.
- Độ dài chuỗi và tên trường.
- Số tham chiếu hoặc liên kết.
- Kích thước dữ liệu sau giải nén/giải mã.
- Số lỗi cú pháp được tích lũy trước khi dừng.
- Thời gian CPU và peak memory.

### Test các kiểu đầu vào

1. Tệp rỗng.
2. Tệp chỉ có ký tự trắng.
3. Một token hoặc node tối thiểu.
4. Tài liệu hợp lệ nhỏ.
5. Tài liệu hợp lệ gần giới hạn byte.
6. Tài liệu hợp lệ gần giới hạn depth.
7. Tài liệu có nhiều node nhưng nông.
8. Tài liệu sâu nhưng hẹp.
9. Tài liệu vượt một giới hạn.
10. Tài liệu bị cắt cụt ở đầu, giữa hoặc cuối.
11. Encoding không hợp lệ hoặc byte sequence sai.
12. Dữ liệu nén có kích thước sau giải nén vượt giới hạn.

### Expected result của parser vượt giới hạn

Khi đầu vào vượt giới hạn, kiểm tra:

- Trả lỗi xác định theo hợp đồng.
- Không crash, treo hoặc làm cạn tài nguyên.
- Không để lại trạng thái một phần gây ảnh hưởng yêu cầu sau.
- Giải phóng buffer, stream và file tạm.
- Không ghi log toàn bộ payload nhạy cảm hoặc quá lớn.
- Không tiếp tục parse vô ích sau khi đã biết giới hạn bị vượt.

Nếu parser cho phép parse một phần, expected result phải mô tả rõ dữ liệu đã chấp nhận và cách báo phần còn lại. Không tự giả định từ chối toàn bộ nếu hợp đồng hỗ trợ streaming hoặc partial result.

## 17. Kiểm thử biểu thức và thuật toán có chi phí tăng nhanh

Một đầu vào nhỏ vẫn có thể gây thời gian xử lý lớn nếu thuật toán có độ phức tạp cao hoặc có trường hợp xấu.

Ví dụ các nhóm cần chú ý:

- Biểu thức chính quy với chuỗi có mẫu lặp gây backtracking lớn.
- Thuật toán so khớp hoặc tìm kiếm với nhiều phần tử trùng.
- Parser có nhiều cách phân tích cú pháp hoặc nhánh thử lại.
- Thuật toán đồ thị phải khám phá nhiều đường đi.
- Bộ giải biểu thức hoặc truy vấn có nhiều toán tử lồng nhau.

Không cần dự đoán chính xác độ phức tạp của mọi đầu vào để thiết kế test. Có thể so sánh thời gian và tài nguyên khi tăng kích thước theo các mức đã chọn, đồng thời xác định giới hạn tối đa.

### Kiểm tra xu hướng tăng chi phí

Với kích thước đầu vào `n`, có thể đo các điểm `n`, `2n`, `4n` trong môi trường được kiểm soát. Mục tiêu là phát hiện xu hướng tăng bất thường, không kết luận Big-O chỉ từ vài lần đo.

Nếu thời gian tăng rất nhanh, hãy:

1. Lưu đầu vào gây chậm.
2. Thu nhỏ đầu vào nếu công cụ hỗ trợ.
3. Kiểm tra đường đi hoặc phần xử lý tiêu tốn thời gian.
4. Xác định đó là hành vi trong miền hợp lệ hay ngoài hợp đồng.
5. So sánh với yêu cầu hiệu năng và giới hạn tài nguyên.

### Đừng nhầm stress testing với fuzzing thông thường

Fuzzing thường ưu tiên số lượng và đa dạng đầu vào để tìm lỗi. Stress/performance testing chủ động dùng dữ liệu lớn, tải và phép đo có kiểm soát để đánh giá năng lực. Có thể dùng cùng generator nhưng nên tách ngân sách, môi trường và tiêu chí pass/fail.

## 18. Kiểm soát thời gian và tài nguyên trong property-based testing

Property test có thể sinh hàng trăm hoặc hàng nghìn đầu vào cho một thuộc tính. Nếu mỗi trường hợp tạo object graph lớn hoặc gọi hệ thống ngoài, tổng thời gian có thể tăng mạnh.

Các thực hành nên áp dụng:

- Giới hạn kích thước collection và độ sâu object graph theo mục tiêu.
- Tách generator nhanh và generator stress.
- Dùng clock hoặc scheduler giả lập khi kiểm tra deadline.
- Đặt timeout cho test và có cơ chế dừng tác vụ thực sự.
- Giới hạn số lần thử lại trong test để tránh vòng lặp không kiểm soát.
- Lưu seed và phản ví dụ.
- Chạy các test tốn tài nguyên trong nhóm riêng hoặc worker cô lập.
- Theo dõi số mẫu bị loại do filter hoặc vượt giới hạn generator.

### Kiểm tra nhiều mức ngân sách

Có thể tổ chức:

| Nhóm test | Kích thước dữ liệu | Thời gian/tài nguyên | Mục tiêu |
|---|---|---|---|
| Property nhanh | Nhỏ đến vừa | Ngân sách thấp | Chạy thường xuyên trong CI |
| Boundary property | Sát giới hạn sản phẩm | Ngân sách trung bình | Kiểm tra biên và từ chối vượt giới hạn |
| Fuzzing campaign | Phân phối đa dạng, có trần | Ngân sách chiến dịch rõ | Khám phá đường đi và phản ví dụ |
| Stress/performance | Lớn theo kế hoạch | Môi trường riêng | Đo năng lực và xu hướng tài nguyên |
| Regression corpus | Input lỗi đã biết | Thời gian ổn định | Bảo vệ lỗi đã sửa |

Không nên dùng cùng một cấu hình generator cho mọi nhóm. Một bộ test nhanh có thể giới hạn đầu vào nhỏ, còn một chiến dịch chuyên sâu dành ngân sách lớn hơn để kiểm tra những trường hợp gần giới hạn sản phẩm.

## 19. Phân loại kết quả: lỗi SUT, timeout hay giới hạn test?

Khi một đầu vào làm test thất bại, cần phân loại đúng nguyên nhân.

| Kết quả quan sát | Cách diễn giải ban đầu | Bằng chứng cần thu thập |
|---|---|---|
| SUT trả lỗi vượt kích thước đúng hợp đồng | Có thể là kết quả mong đợi | Mã lỗi, thông điệp và trạng thái sau xử lý |
| SUT crash hoặc hết bộ nhớ với input hợp lệ trong giới hạn | Có thể là lỗi sản phẩm | Heap/stack, input, log và môi trường |
| Input vượt ngân sách generator trước khi gọi SUT | Test harness loại input | Kích thước, cấu hình generator và lý do loại |
| Test runner hết timeout | Timeout của test hoặc SUT cần điều tra | Wall time, CPU time, thread dump, input và timeout layer |
| Worker bị kill do memory limit | Vượt ngân sách worker hoặc SUT tiêu thụ bất thường | Peak memory, exit code, container limit và input |
| Dịch vụ ngoài phản hồi chậm | Có thể là môi trường/phụ thuộc | Trace, thời gian chờ và trạng thái phụ thuộc |
| Input bị parse một phần | Có thể đúng hoặc sai theo hợp đồng | Offset, số byte đọc, trạng thái và quy tắc partial result |

Không nên tự động gắn nhãn mọi timeout là lỗi hiệu năng của SUT. Hãy kiểm tra test harness, máy chạy, phụ thuộc ngoài và loại thời gian đang đo.

### Báo cáo một phản ví dụ vượt ngân sách

Một báo cáo có ích nên ghi:

- Test hoặc fuzz target.
- Input hoặc seed và cách tái hiện.
- Kích thước byte, depth, số node hoặc số phần tử.
- Thời gian wall-clock và CPU nếu có.
- Bộ nhớ/stack và giới hạn được áp dụng.
- Lớp timeout hoặc resource limit đã kích hoạt.
- Hành vi quan sát được của SUT.
- Kỳ vọng theo hợp đồng.
- Kết luận ban đầu và bước xác minh tiếp theo.

## 20. Ví dụ thiết kế hoàn chỉnh: parser tài liệu JSON

Giả sử một dịch vụ nhận tài liệu JSON. Quy tắc giả định để minh họa:

- Payload tối đa 1 MiB theo byte UTF-8.
- Độ sâu lồng nhau tối đa 32 theo quy ước root là cấp 1.
- Tổng số node tối đa 20.000.
- Parser phải trả kết quả hoặc lỗi có kiểm soát trong 500 ms trên môi trường kiểm thử đã chuẩn hóa với các input thuộc bộ test chức năng.
- Khi vượt giới hạn, không được làm tiến trình dừng bất thường hoặc giữ tài nguyên vô thời hạn.

Các giá trị trên chỉ là ví dụ. Hệ thống thực tế phải lấy giới hạn từ hợp đồng và SLA được phê duyệt.

### Xác định yếu tố và miền test

| Yếu tố | Miền/giá trị đại diện | Giới hạn |
|---|---|---|
| Byte payload | 0, 1, dưới ngưỡng, tại ngưỡng, trên ngưỡng | 1 MiB |
| Depth | 1, 2, dưới ngưỡng, tại ngưỡng, trên ngưỡng | 32 cấp |
| Node count | Ít, gần giới hạn, tại giới hạn, vượt giới hạn | 20.000 node |
| Cấu trúc | Chuỗi dài, mảng rộng, object sâu, hỗn hợp | Theo miền JSON |
| Thời gian | Hoàn tất, sát timeout, timeout | 500 ms theo môi trường ví dụ |

### Test case

| ID | Dữ liệu | Kỳ vọng |
|---|---|---|
| JSON-EMPTY | Payload rỗng | Trả lỗi cú pháp theo hợp đồng; không crash |
| JSON-SMALL | Object nhỏ hợp lệ | Parse thành công và dữ liệu đúng |
| JSON-BYTE-BELOW | Hợp lệ, nhỏ hơn 1 byte so với giới hạn | Parse thành công nếu các giới hạn khác đạt |
| JSON-BYTE-AT | Hợp lệ, đúng 1 MiB | Parse thành công nếu các giới hạn khác đạt |
| JSON-BYTE-OVER | Hợp lệ về cú pháp nhưng lớn hơn 1 MiB | Từ chối do kích thước trước hoặc trong parse theo hợp đồng |
| JSON-DEPTH-AT | Độ sâu đúng 32 | Parse thành công |
| JSON-DEPTH-OVER | Độ sâu 33 | Từ chối có kiểm soát; không StackOverflowError |
| JSON-NODES-AT | Đúng 20.000 node | Parse thành công nếu các giới hạn khác đạt |
| JSON-NODES-OVER | 20.001 node | Từ chối có kiểm soát |
| JSON-WIDE | Mảng nông có nhiều node | Xác minh node count và thời gian |
| JSON-DEEP | Object lồng sâu nhưng ít node | Xác minh depth độc lập với node count |
| JSON-UNICODE | Chuỗi Unicode có nhiều byte UTF-8 | Đo byte đúng theo charset |
| JSON-TIME | Input hợp lệ có chi phí xử lý cao nhưng trong giới hạn | Hoàn tất trong ngưỡng đã xác định |
| JSON-MALFORMED | Cắt cụt hoặc cú pháp sai gần giới hạn | Lỗi có kiểm soát và giải phóng tài nguyên |

### Oracle và bằng chứng

- Kiểm tra số byte bằng cùng cách mã hóa mà hợp đồng sử dụng.
- Dùng generator tạo cấu trúc với depth và node count được kiểm soát.
- Xác minh parser không vượt giới hạn đã công bố.
- Kiểm tra loại lỗi và trạng thái của dịch vụ sau khi từ chối.
- Ghi thời gian xử lý, nhưng chỉ so sánh với SLA trên môi trường đã chuẩn hóa.
- Chạy input vượt giới hạn trong worker cô lập để bảo vệ toàn bộ test suite.

## 21. Ví dụ Java: tạo input có giới hạn và đo kích thước

Một generator tốt cần tránh tạo cấu trúc không kiểm soát. Ví dụ đơn giản sau tạo payload có độ dài byte xác định bằng ký tự ASCII; với Unicode, cần tính byte sau khi mã hóa.

```java
import java.nio.charset.StandardCharsets;

static byte[] asciiPayload(int byteCount) {
    if (byteCount < 0) {
        throw new IllegalArgumentException("byteCount must be non-negative");
    }

    byte[] bytes = new byte[byteCount];
    for (int i = 0; i < bytes.length; i++) {
        bytes[i] = 'a';
    }
    return bytes;
}

static int utf8Size(String value) {
    return value.getBytes(StandardCharsets.UTF_8).length;
}
```

Với payload JSON, không thể chỉ lặp ký tự tùy ý nếu muốn giữ cú pháp hợp lệ. Nên tạo cấu trúc từ object hoặc generator domain, serialize bằng serializer thực tế, rồi điều chỉnh số phần tử/độ dài trường để đạt kích thước mục tiêu. Sau khi serialize, xác minh byte length vì overhead dấu ngoặc, tên trường và dấu phân cách cũng chiếm dung lượng.

### Xây cấu trúc theo depth và node count

Khi cần test độ sâu, generator phải biết số cấp hiện tại hoặc độ sâu còn lại. Khi cần test tổng node, duy trì bộ đếm ngân sách chung. Nếu hai giới hạn cùng tồn tại, generator phải dừng tạo child khi một trong hai ngân sách cạn.

```text
generate(nodeBudget, remainingDepth):
  if nodeBudget == 0:
      return leaf

  if remainingDepth == 0:
      return leaf

  choose childCount within remaining node budget
  generate each child with reduced budget and depth
```

Pseudocode này cần một chiến lược phân chia `nodeBudget` giữa các nhánh để tổng node không vượt giới hạn. Không nên truyền cùng nguyên ngân sách cho mọi child, vì tổng số node có thể vượt giới hạn theo cấp số nhân.

## 22. Kiểm thử streaming và đầu vào được đọc theo từng phần

Không phải hệ thống nào cũng nhận toàn bộ payload vào bộ nhớ trước khi xử lý. Streaming parser, upload và consumer có thể đọc từng chunk.

Các đại lượng cần xem xét:

- Kích thước mỗi chunk.
- Tổng số byte đã đọc.
- Số chunk.
- Chunk rỗng hoặc chunk cuối.
- Dữ liệu bị ngắt giữa một token hoặc ký tự đa byte.
- Tốc độ gửi dữ liệu và thời gian chờ giữa các chunk.
- Hành vi khi tổng byte vượt giới hạn giữa chừng.

### Test condition cho streaming

1. Một chunk chứa toàn bộ payload nhỏ.
2. Nhiều chunk nhỏ ghép thành payload hợp lệ.
3. Chunk kết thúc ngay tại biên token.
4. Chunk kết thúc giữa chuỗi UTF-8 đa byte.
5. Tổng byte bằng giới hạn.
6. Tổng byte vượt giới hạn ở chunk cuối.
7. Producer ngừng gửi trước khi payload hoàn tất.
8. Producer gửi chậm hơn timeout hoặc deadline.
9. Consumer bị hủy giữa quá trình đọc.

Expected result cần xác minh dữ liệu đã đọc, trạng thái stream, lỗi, việc giải phóng tài nguyên và khả năng xử lý yêu cầu kế tiếp. Không được chỉ kiểm tra exception mà bỏ qua socket, file descriptor hoặc buffer còn mở.

## 23. Thời gian và dữ liệu phụ thuộc vào môi trường

Một test thời gian có thể không ổn định nếu phụ thuộc vào tải CPU, GC, I/O hoặc lịch chạy thread. Để giảm nhiễu:

- Tách kiểm tra logic timeout khỏi benchmark hiệu năng.
- Dùng clock giả lập cho quy tắc deadline nếu có thể.
- Dùng scheduler giả lập để kiểm tra backoff hoặc retry.
- Chạy benchmark trên môi trường chuẩn hóa.
- Warm-up JVM khi đo hiệu năng dài hạn.
- Lặp nhiều lần và xem phân phối thay vì chỉ lấy một mẫu.
- Ghi thông tin cấu hình máy, JVM, heap và số worker.
- Không dùng thời gian tuyệt đối quá sát làm assertion chức năng.

Nếu mục tiêu là kiểm tra hệ thống dừng khi quá deadline, có thể dùng thời gian giả lập để xác minh logic và một test tích hợp giới hạn thời gian rộng hơn để xác minh wiring thực tế.

## 24. Giới hạn bảo vệ không được che giấu lỗi sản phẩm

Một lỗi có thể bị bỏ qua nếu generator hoặc harness loại input trước khi SUT nhận nó. Ví dụ, sản phẩm chấp nhận payload 1 MiB nhưng generator chỉ tạo tối đa 64 KiB; test không thể phát hiện lỗi tại giới hạn thực.

Các câu hỏi rà soát:

- Generator có tạo dữ liệu sát giới hạn sản phẩm không?
- Harness có timeout thấp hơn SLA khiến test không thể xác minh yêu cầu không?
- Input bị loại trước SUT có được ghi nhận hay bị tính như một lần test thành công?
- Cấu hình fuzzing có bỏ qua input lớn mà không có chiến dịch riêng không?
- Có test độc lập cho trường hợp vượt giới hạn và từ chối đúng không?
- Có test cho dữ liệu lớn nhưng hợp lệ không?

Khi generator bỏ một input vì vượt ngân sách test, đó không phải là kết quả pass của SUT. Báo cáo cần phân biệt `discarded`, `skipped`, `timed out`, `crashed`, `rejected by product` và `passed` theo định nghĩa rõ ràng.

## 25. Sai lầm thường gặp

- **Chỉ giới hạn số byte.** Bỏ sót cấu trúc sâu, nhiều node hoặc thuật toán có chi phí cao.
- **Chỉ giới hạn độ sâu.** Một cấu trúc nông vẫn có thể có hàng triệu phần tử.
- **Không thống nhất cách đếm depth.** Test biên cho kết quả khác nhau giữa các thành phần.
- **Nhầm ký tự với byte.** Unicode làm kích thước sau mã hóa khác số ký tự.
- **Không xét kích thước sau giải nén.** Đầu vào truyền nhỏ nhưng dữ liệu tạo ra lớn.
- **Dùng timeout test làm SLA sản phẩm.** Hai ngưỡng có mục đích và phạm vi khác nhau.
- **Timeout chỉ ngừng chờ mà không dừng tác vụ.** Worker vẫn có thể tiếp tục tiêu thụ tài nguyên.
- **Chỉ kiểm tra input nhỏ.** Không kiểm tra giá trị tại và vượt giới hạn.
- **Chỉ kiểm tra input lớn.** Bỏ qua các lớp rỗng, tối thiểu và cấu trúc nhỏ nhưng sâu.
- **Sinh dữ liệu quá rộng rồi lọc bỏ phần lớn.** Làm giảm số mẫu hợp lệ và hiệu quả chiến dịch.
- **Không kiểm soát tổng node của cây nhiều nhánh.** Độ sâu bị giới hạn nhưng số node vẫn bùng nổ.
- **Không phát hiện chu trình trong đồ thị.** Thuật toán duyệt có thể lặp vô hạn.
- **Trộn fuzzing với stress test.** Khó phân biệt mục tiêu khám phá lỗi với đo năng lực.
- **Không lưu seed và input gây lỗi.** Không thể tái hiện phản ví dụ.
- **Coi input bị loại là test pass.** Báo cáo coverage và kết quả bị sai lệch.
- **Không thu thập bằng chứng khi timeout hoặc OOM.** Khó xác định lỗi thuộc SUT, harness hay môi trường.

## 26. Quy trình thiết kế giới hạn cho đầu vào kiểm thử

1. **Đọc yêu cầu nguồn.** Xác định giới hạn sản phẩm, SLA, hợp đồng payload và các ràng buộc tài nguyên.
2. **Xác định loại dữ liệu.** Tệp, chuỗi, JSON/XML, collection, đồ thị, stream, biểu thức hoặc lệnh.
3. **Chọn đơn vị đo.** Byte, code point, token, node, depth, edge, số phần tử hoặc thời gian.
4. **Xác định phạm vi đếm.** Mỗi phần tử, mỗi collection, mỗi tài liệu, mỗi request hay toàn chiến dịch.
5. **Định nghĩa cách đếm.** Root depth, byte sau mã hóa, node tham chiếu và kích thước sau giải nén.
6. **Đặt giá trị biên.** Tối thiểu, 0, 1, `L-1`, `L`, `L+1` và các giá trị đại diện.
7. **Tạo hình dạng cấu trúc khác nhau.** Rộng/nông, hẹp/sâu, nhiều node, chu trình hoặc dữ liệu hỗn hợp.
8. **Đặt ngân sách thời gian và tài nguyên.** Per-input, per-test, worker, campaign và CI job.
9. **Thiết kế cơ chế dừng.** Timeout, cancellation, process isolation, cleanup và báo cáo.
10. **Xây generator/corpus có kiểm soát.** Tạo dữ liệu hợp lệ, ngoài giới hạn và malformed với phân phối hữu ích.
11. **Định nghĩa oracle.** Phản hồi, trạng thái, tài nguyên, thời gian và hành vi giải phóng.
12. **Phân loại kết quả.** Pass, reject by contract, discarded, timeout, crash, resource exhaustion hoặc môi trường lỗi.
13. **Lưu bằng chứng và khả năng tái hiện.** Seed, input, cấu hình, log và phiên bản.
14. **Rà soát lại giới hạn.** Khi hợp đồng, môi trường, parser hoặc cấu trúc dữ liệu thay đổi.

### Mẫu đặc tả giới hạn

| Trường | Nội dung cần ghi |
|---|---|
| Requirement ID | Mã yêu cầu hoặc SLA nguồn |
| Input type | Loại đầu vào được kiểm tra |
| Size unit | Byte, code point, token, node, phần tử... |
| Product limit | Giới hạn do hợp đồng quy định |
| Test generator limit | Trần dữ liệu được sinh |
| Depth definition | Cách đếm cấp lồng nhau |
| Width/node limit | Giới hạn phần tử, node hoặc cạnh |
| Time budget | CPU/wall-clock/deadline và phạm vi áp dụng |
| Resource budget | Heap, stack, disk, thread, network... |
| Overflow behavior | Từ chối, dừng, partial result hoặc hành vi khác |
| Cleanup behavior | Cách giải phóng tài nguyên khi lỗi/timeout |
| Evidence | Input, seed, metrics, log và kết quả |

### Mẫu test case cho giới hạn

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã test duy nhất |
| Requirement/Limit ID | Giới hạn đang xác minh |
| Input shape | Rộng, sâu, lớn, malformed hoặc hỗn hợp |
| Size/depth | Giá trị cụ thể và đơn vị |
| Seed/input artifact | Cách tái tạo dữ liệu |
| Preconditions | Cấu hình và trạng thái môi trường |
| Execution budget | Timeout và giới hạn tài nguyên của test |
| Expected result | Chấp nhận, từ chối hoặc hoàn tất trong ngân sách |
| Cleanup expectation | Buffer, stream, file, thread và trạng thái được giải phóng |
| Evidence | Thời gian, bộ nhớ, lỗi, response và log |

## 27. Checklist trước khi chạy fuzzing hoặc test dữ liệu ngẫu nhiên

- Đã xác định giới hạn sản phẩm từ yêu cầu hoặc hợp đồng có thẩm quyền.
- Đã tách giới hạn sản phẩm khỏi giới hạn generator, harness và campaign.
- Đơn vị kích thước phù hợp với dữ liệu thực tế.
- Byte, ký tự, code point và kích thước sau giải nén được phân biệt khi cần.
- Đã định nghĩa cách đếm độ sâu, độ rộng và tổng số node.
- Có test cho 0, 1, dưới giới hạn, đúng giới hạn và vượt giới hạn.
- Có cấu trúc rộng/nông và hẹp/sâu nếu dữ liệu lồng nhau.
- Đã xem xét chu trình, tham chiếu lặp và đệ quy.
- Timeout có phạm vi rõ và cơ chế dừng tác vụ thực sự.
- CPU, memory, stack, disk và phụ thuộc ngoài được giới hạn khi cần.
- Có ngân sách riêng cho một input, một test, worker và toàn chiến dịch.
- Generator tạo được dữ liệu biên mà không loại bỏ phần lớn mẫu.
- Corpus đa dạng và có seed hoặc artifact để tái hiện.
- Kết quả timeout, crash, reject và discard được phân loại riêng.
- Có kiểm tra cleanup và trạng thái sau khi từ chối hoặc timeout.
- Có báo cáo đủ dữ liệu để xác định lỗi thuộc SUT, harness hay môi trường.

Giới hạn kích thước, độ sâu và thời gian là một phần của thiết kế test, không chỉ là cấu hình chạy. Khi xác định đúng đơn vị đo, phạm vi đếm, giá trị biên và ngân sách tài nguyên, nhóm có thể khám phá đầu vào lớn hoặc bất thường mà vẫn giữ chiến dịch ổn định. Quan trọng hơn, mỗi kết quả có thể được diễn giải theo hợp đồng: đầu vào hợp lệ phải được xử lý đúng trong giới hạn, đầu vào vượt giới hạn phải bị xử lý có kiểm soát, và lỗi do harness hoặc môi trường phải được phân biệt rõ với lỗi của sản phẩm.
