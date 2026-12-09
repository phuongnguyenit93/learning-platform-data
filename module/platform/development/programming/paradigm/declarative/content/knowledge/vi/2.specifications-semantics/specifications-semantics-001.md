# Đặc tả (specification) và hợp đồng về kết quả hợp lệ

Trong lập trình khai báo, ta mô tả **kết quả cần có và những điều kiện mà kết quả phải thỏa mãn**. Engine hoặc runtime chịu trách nhiệm tìm cách thực thi mô tả đó. Vì vậy, trước khi viết một truy vấn SQL, một pipeline Java Stream, một bộ ràng buộc hay một tệp cấu hình desired state, ta cần xác định rõ thế nào là kết quả hợp lệ.

Một **đặc tả** (specification) là mô tả có thể kiểm tra được về hành vi mong muốn của hệ thống hoặc một thành phần. Một **hợp đồng** (contract) cụ thể hóa đặc tả thành các điều kiện mà bên gọi phải bảo đảm và các bảo đảm mà bên thực thi phải cung cấp. Đặc tả càng rõ thì engine càng có ít chỗ phải tự suy đoán, người viết càng dễ kiểm thử, và hệ thống càng có nhiều cơ hội tối ưu cách thực thi mà vẫn giữ đúng ý nghĩa.

## 1. Đặc tả trả lời câu hỏi nào?

Hãy xét yêu cầu: “Lấy tổng doanh thu từ các đơn hàng đã thanh toán của từng khách hàng”. Yêu cầu này cho biết mục tiêu, nhưng chưa đủ để hai nhóm phát triển độc lập tạo ra cùng một kết quả. Ta còn cần làm rõ:

- “Đã thanh toán” được xác định bằng trạng thái nào? Giá trị thiếu hoặc không xác định được xử lý ra sao?
- Doanh thu tính theo giá trị trước hay sau giảm giá, có bao gồm phí vận chuyển và thuế không?
- Đơn hàng bị hủy sau khi thanh toán có được tính không?
- Hai đơn hàng có cùng mã được xem là một hay hai bản ghi?
- Khách hàng chưa có đơn hàng có xuất hiện trong kết quả với tổng bằng 0 không?
- Kết quả có cần sắp xếp theo tổng doanh thu hay không?
- Số tiền dùng đơn vị tiền tệ nào và làm tròn ở bước nào?

Nếu các điểm này không được quy định, hai triển khai đều có thể trông hợp lý nhưng cho kết quả khác nhau. Đặc tả biến một yêu cầu ngôn ngữ tự nhiên thành những điều kiện có thể thảo luận, thực thi hoặc kiểm tra.

Đặc tả thường cần trả lời năm câu hỏi:

1. **Mục tiêu:** Hệ thống cần tạo ra kết quả hoặc trạng thái nào?
2. **Miền dữ liệu:** Đầu vào nào được chấp nhận, kiểu dữ liệu và giới hạn của chúng là gì?
3. **Điều kiện hợp lệ:** Những thuộc tính nào bắt buộc đúng với mọi kết quả?
4. **Ngữ nghĩa:** Các trường hợp như giá trị rỗng, dữ liệu trùng, thứ tự, lỗi và đồng thời được hiểu thế nào?
5. **Bảo đảm vận hành:** Có yêu cầu nào về thời gian, tài nguyên, tính nhất quán, khả năng phục hồi hoặc tác dụng phụ không?

Không phải đặc tả nào cũng cần hình thức toán học. Một tài liệu ngắn có ví dụ đầu vào, đầu ra và trường hợp biên đôi khi là cách diễn đạt phù hợp nhất. Tuy nhiên, các điều kiện quan trọng phải đủ chính xác để người khác có thể đánh giá một kết quả là đạt hay không đạt.

## 2. Hợp đồng: tiền điều kiện, hậu điều kiện và bất biến

Hợp đồng phần mềm mô tả trách nhiệm ở ranh giới giữa bên sử dụng và bên cung cấp một chức năng.

- **Tiền điều kiện** (precondition): điều kiện phải đúng trước khi thao tác được gọi. Bên gọi chịu trách nhiệm cung cấp đầu vào thỏa mãn điều kiện này.
- **Hậu điều kiện** (postcondition): điều kiện mà kết quả phải thỏa mãn khi thao tác hoàn tất thành công. Bên thực thi chịu trách nhiệm bảo đảm điều kiện này.
- **Bất biến** (invariant): thuộc tính phải luôn đúng trong phạm vi được quy định, chẳng hạn trong suốt vòng đời của một đối tượng hoặc sau mỗi giao dịch được xác nhận.

Một cách biểu diễn quen thuộc trong logic Hoare là:

~~~text
{ P }  C  { Q }
~~~

Trong đó **P** là tiền điều kiện, **C** là thao tác, còn **Q** là hậu điều kiện. Có thể đọc là: nếu **P** đúng trước khi thực hiện **C** và **C** kết thúc, thì **Q** đúng sau khi thực hiện. Đây là cách diễn đạt tính đúng đắn từng phần; nếu yêu cầu còn bao gồm việc thao tác phải kết thúc, đặc tả cần nêu thêm điều kiện về tính kết thúc.

Ví dụ, một chức năng chuyển tiền có thể có hợp đồng:

~~~text
Tiền điều kiện:
  - Tài khoản nguồn và tài khoản đích tồn tại.
  - Số tiền chuyển lớn hơn 0.
  - Tài khoản nguồn có đủ số dư khả dụng.

Hậu điều kiện khi thành công:
  - Số dư tài khoản nguồn giảm đúng số tiền chuyển.
  - Số dư tài khoản đích tăng đúng số tiền chuyển.
  - Tổng số dư của hai tài khoản không đổi.
  - Giao dịch được ghi nhận đúng một lần.

Bất biến:
  - Số dư không được âm, nếu chính sách tài khoản không cho phép thấu chi.
~~~

Hợp đồng cũng phải mô tả trường hợp thất bại. Nếu tài khoản đích không tồn tại, hệ thống có từ chối toàn bộ giao dịch không? Nếu lỗi xảy ra sau khi đã trừ tiền ở tài khoản nguồn, hệ thống hoàn tác thế nào? Một đặc tả chỉ mô tả đường đi thành công chưa đủ để bảo vệ tính đúng đắn của hệ thống.

Trong lập trình khai báo, hợp đồng thường được thể hiện trực tiếp bằng điều kiện lọc, ràng buộc, schema, kiểu dữ liệu hoặc cấu hình. Dù vậy, các điều kiện về lỗi, tính nhất quán và tác dụng phụ vẫn cần được làm rõ nếu ngôn ngữ hoặc engine không biểu đạt chúng đầy đủ.

## 3. Đặc tả kết quả trong SQL

SQL là ví dụ điển hình của cách khai báo: câu truy vấn nêu dữ liệu cần lấy và các điều kiện cần thỏa mãn; hệ quản trị cơ sở dữ liệu quyết định kế hoạch thực thi.

~~~sql
SELECT department, COUNT(*) AS headcount
FROM employees
WHERE active = TRUE
GROUP BY department
HAVING COUNT(*) >= 3;
~~~

Đặc tả mà truy vấn trên thể hiện có thể diễn giải như sau:

- Chỉ xét các hàng nhân viên có **active = TRUE**.
- Gom các hàng theo **department**.
- Tính số hàng trong mỗi nhóm.
- Chỉ giữ nhóm có ít nhất ba hàng.
- Trả về phòng ban và số nhân viên tương ứng.

Truy vấn không quy định phải đọc bảng theo thứ tự nào, dùng chỉ mục nào hay thực hiện phép gom nhóm bằng thuật toán nào. Bộ tối ưu truy vấn có thể lựa chọn kế hoạch khác nhau, miễn là kết quả quan sát được tuân theo ngữ nghĩa SQL.

Tuy nhiên, **ngữ nghĩa mặc định của SQL cũng là một phần của hợp đồng**:

- SQL thường xử lý kết quả như một tập đa trị (bag/multiset): các hàng trùng vẫn có thể xuất hiện, trừ khi dùng **DISTINCT** hoặc một quy tắc khác loại bỏ chúng.
- Điều kiện trong **WHERE** chỉ giữ hàng có biểu thức đánh giá là **TRUE**. Hàng cho kết quả **FALSE** hoặc **UNKNOWN** đều bị loại. **UNKNOWN** thường xuất hiện khi phép so sánh liên quan đến **NULL**.
- Trong **GROUP BY**, các giá trị **NULL** của cùng một biểu thức nhóm được gom vào cùng nhóm.
- **COUNT(*)** đếm số hàng; **COUNT(column)** chỉ đếm hàng mà biểu thức cột không phải **NULL**.
- Không có **ORDER BY** thì không có bảo đảm về thứ tự hàng trả về, kể cả khi kết quả nhiều lần chạy tình cờ giống nhau.

Nếu hợp đồng yêu cầu kết quả theo thứ tự giảm dần của số nhân viên, cần viết rõ:

~~~sql
ORDER BY headcount DESC, department ASC;
~~~

Việc thêm tiêu chí phụ **department ASC** giúp xác định thứ tự khi nhiều phòng ban có cùng số nhân viên. Nếu bỏ tiêu chí phụ, thứ tự giữa các hàng đồng hạng vẫn chưa được xác định đầy đủ.

Các ràng buộc dữ liệu cũng có thể thực thi một phần hợp đồng ngay tại cơ sở dữ liệu:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    name       VARCHAR(200) NOT NULL,
    price      DECIMAL(12, 2) NOT NULL CHECK (price >= 0)
);
~~~

Ở đây, khóa chính yêu cầu mã sản phẩm duy nhất và không rỗng; **NOT NULL** bắt buộc có tên và giá; **CHECK** giới hạn giá không âm. Các ràng buộc này giúp dữ liệu không hợp lệ bị từ chối tại nơi lưu trữ, thay vì chỉ dựa vào quy ước trong từng ứng dụng.

## 4. Đặc tả trong Java Stream

Java Stream cho phép mô tả một chuỗi phép biến đổi trên dữ liệu. Ví dụ:

~~~java
long totalCents = orders.stream()
    .filter(Order::isPaid)
    .mapToLong(Order::totalCents)
    .sum();
~~~

Đoạn mã mô tả kết quả là tổng số xu của các đơn hàng mà **isPaid()** trả về **true**. Có thể đọc pipeline theo ba phần:

1. **filter** quy định điều kiện chọn phần tử.
2. **mapToLong** quy định cách chuyển mỗi phần tử được chọn thành giá trị số.
3. **sum** quy định phép tổng hợp kết quả.

Đặc tả nghiệp vụ tương ứng vẫn cần làm rõ **isPaid()** có xử lý đúng các trạng thái hoàn tiền, thanh toán một phần hoặc tranh chấp hay không; **totalCents()** đã bao gồm những khoản nào; và danh sách đầu vào có thể chứa đơn hàng trùng hay không. Stream chỉ biểu đạt các phép toán được viết trong pipeline, không tự giải quyết những quy tắc nghiệp vụ chưa được định nghĩa.

Stream tách mô tả phép biến đổi khỏi nhiều chi tiết thực thi:

- Các phép trung gian như **filter** và **mapToLong** thường được thực hiện lười; thao tác đầu cuối như **sum** mới kích hoạt quá trình xử lý.
- Với stream song song, runtime có thể chia dữ liệu và xử lý trên nhiều luồng. Điều này phù hợp hơn khi các phép biến đổi không có trạng thái dùng chung, không can thiệp vào nguồn dữ liệu và phép tổng hợp có tính chất phù hợp với việc kết hợp kết quả.
- Không nên dựa vào thứ tự thực hiện của các thao tác có tác dụng phụ trong pipeline song song. **forEach** không bảo đảm thứ tự gặp ban đầu; nếu cần giữ thứ tự đó, có thể dùng **forEachOrdered** khi phù hợp.

Vì vậy, một hợp đồng tốt cho pipeline cần nói rõ kết quả cần tính, quy tắc xử lý phần tử, thứ tự có ý nghĩa hay không, và các thao tác có được phép gây tác dụng phụ hay không. Khi có thể, nên giữ các phép biến đổi thuần (pure) để runtime có nhiều tự do tối ưu và kết quả dễ dự đoán hơn.

## 5. Đặc tả bằng logic và ràng buộc

Trong lập trình logic hoặc lập trình ràng buộc (constraint programming), ta mô tả các mệnh đề phải đúng. Engine tìm lời giải thỏa mãn chúng. Người viết đặc tả không nhất thiết phải nêu thứ tự thử từng giá trị hay chiến lược tìm kiếm.

Ví dụ bài toán xếp lịch có tập công việc, phòng họp và khung giờ. Ta có thể yêu cầu:

- Mỗi công việc được gán đúng một phòng và một khung giờ.
- Hai công việc cần cùng một phòng không được trùng khung giờ.
- Công việc chỉ được xếp vào phòng có đủ sức chứa.
- Một số công việc phải diễn ra trước công việc khác.

Có thể viết các điều kiện ở dạng gần với logic:

~~~text
Với mọi công việc t:
  tồn tại đúng một cặp (phòng, khung giờ) được gán cho t.

Với mọi hai công việc t1, t2 khác nhau:
  nếu chúng dùng cùng một phòng,
  thì khung giờ của chúng không được chồng lấn.

Với mọi công việc t:
  sức chứa của phòng được gán cho t >= số người tham dự t.
~~~

Một lời giải là một phương án gán thỏa mãn tất cả điều kiện. Có thể tồn tại nhiều lời giải. Nếu nghiệp vụ cần phương án có tổng chi phí thấp nhất hoặc ít thay đổi lịch cũ nhất, phải bổ sung **hàm mục tiêu** (objective function). “Tìm một lời giải hợp lệ” và “tìm lời giải tối ưu” là hai yêu cầu khác nhau.

Khi không có lời giải, engine cần cung cấp cách biểu diễn trạng thái không thỏa mãn hoặc thông tin chẩn đoán đủ dùng. Trong một số hệ thống, việc chỉ ra tập ràng buộc xung đột (unsatisfiable core) giúp người vận hành hiểu tại sao yêu cầu không thể đồng thời được đáp ứng.

## 6. Đặc tả trạng thái mong muốn và cơ chế hội tụ

Trong mô hình desired state, người vận hành khai báo trạng thái đích, ví dụ một dịch vụ cần có ba bản sao đang hoạt động và sử dụng một phiên bản ứng dụng xác định:

~~~yaml
service:
  replicas: 3
  image: registry.example/app:v2
~~~

Đây là cấu hình minh họa cho ý tưởng desired state, không phải schema dùng được nguyên trạng cho mọi nền tảng. Một controller có thể đọc trạng thái mong muốn, quan sát trạng thái thực tế rồi thực hiện các hành động để đưa hệ thống tiến gần đến trạng thái đích.

Quy trình thường có dạng:

~~~text
Đọc desired state
        |
        v
Quan sát actual state
        |
        v
Tính phần chênh lệch
        |
        v
Thực hiện hành động điều chỉnh
        |
        v
Quan sát lại và tiếp tục hội tụ
~~~

Đặc tả tập trung vào trạng thái cần đạt; controller quyết định các bước tạo, cập nhật hoặc loại bỏ tài nguyên. Vì quá trình điều chỉnh có thể lặp lại, thao tác điều khiển nên được thiết kế để có thể chạy nhiều lần mà không tạo ra thay đổi sai lệch ngoài ý muốn. Đây là yêu cầu về tính lặp an toàn (idempotency) ở mức hành động hoặc quy trình.

Không nên diễn giải “đã khai báo desired state” thành “trạng thái thực tế đã thay đổi ngay lập tức”. Việc hội tụ còn phụ thuộc vào controller, quyền truy cập, tài nguyên, mạng, trạng thái phụ thuộc và chính sách lỗi. Đặc tả vận hành cần nêu trạng thái nào được xem là hoàn tất, thời hạn hội tụ mong muốn, cách báo lỗi và cách xử lý khi chỉ một phần tài nguyên được cập nhật.

## 7. Đặc tả và cách engine thực thi

Đặc tả và thuật toán thực thi liên quan với nhau nhưng không phải một thứ.

| Khía cạnh | Đặc tả | Cách thực thi |
|---|---|---|
| Câu hỏi | Kết quả nào được chấp nhận? | Tạo kết quả bằng cách nào? |
| Trọng tâm | Điều kiện, quan hệ, ràng buộc, bất biến | Thuật toán, thứ tự thao tác, cấu trúc dữ liệu |
| Ví dụ SQL | Lọc, nhóm, điều kiện, cột cần trả về | Chọn chỉ mục, thứ tự join, cách quét bảng |
| Ví dụ Stream | Lọc phần tử và tổng hợp giá trị | Duyệt tuần tự hay chia việc song song |
| Ví dụ constraint | Các điều kiện của một lịch hợp lệ | Chiến lược tìm kiếm và cắt tỉa nhánh |
| Ví dụ desired state | Số bản sao và phiên bản cần có | Tạo, cập nhật hoặc xóa tài nguyên |

Một engine thường phải phân tích mô tả, kiểm tra cú pháp và kiểu, xây dựng kế hoạch, thực thi, rồi trả kết quả hoặc trạng thái. Từng loại engine có quy trình riêng, nhưng nguyên tắc chung là các bước tối ưu không được làm thay đổi những thuộc tính mà đặc tả bảo đảm.

Ví dụ, bộ tối ưu SQL có thể đổi thứ tự kết hợp bảng nếu kết quả vẫn tương đương theo ngữ nghĩa truy vấn. Bộ giải ràng buộc có thể thử biến theo thứ tự khác nhau nhưng vẫn phải trả lời thỏa mãn toàn bộ ràng buộc. Controller có thể chọn cách cập nhật tài nguyên khác nhau nhưng trạng thái quan sát cuối cùng phải đáp ứng mục tiêu đã khai báo.

Điều này tạo ra một lợi ích quan trọng: người viết có thể thay đổi cách triển khai hoặc để engine tự tối ưu mà không cần thay đổi hợp đồng với bên sử dụng. Tuy nhiên, quyền tự do của engine chỉ tồn tại trong phạm vi ngữ nghĩa đã xác định. Nếu đặc tả bỏ sót thứ tự, tính duy nhất, cách xử lý **NULL** hay tác dụng phụ, kết quả có thể khác nhau mà không vi phạm phần mô tả hiện có.

## 8. Cách viết một đặc tả đủ rõ

Có thể dùng mẫu sau khi mô tả một truy vấn, pipeline, bộ quy tắc hoặc cấu hình:

~~~text
Mục tiêu:
  Kết quả hoặc trạng thái cần đạt.

Đầu vào:
  Kiểu dữ liệu, miền giá trị, điều kiện hợp lệ và nguồn dữ liệu.

Tiền điều kiện:
  Điều kiện phải đúng trước khi xử lý.

Hậu điều kiện:
  Thuộc tính bắt buộc của kết quả khi thành công.

Bất biến và ràng buộc:
  Điều kiện phải luôn đúng hoặc phải đúng với mọi phần tử/kết quả.

Ngữ nghĩa trường hợp biên:
  NULL/thiếu dữ liệu, dữ liệu trùng, tập rỗng, thứ tự, độ chính xác.

Lỗi và tác dụng phụ:
  Cách từ chối, hoàn tác, thử lại, ghi nhận hoặc thay đổi trạng thái.

Yêu cầu vận hành:
  Thời gian, tài nguyên, tính nhất quán và điều kiện hoàn tất.

Ví dụ chấp nhận:
  Một số đầu vào và kết quả mong đợi, gồm cả trường hợp biên.
~~~

Không phải mục nào cũng cần áp dụng cho mọi bài toán. Hãy bổ sung mục khi nó ảnh hưởng đến tính đúng đắn hoặc cách sử dụng kết quả. Với những yêu cầu có nhiều cách hiểu, nên ghi rõ quyết định đã thống nhất và lý do.

Một cách kiểm tra chất lượng đặc tả là đưa nó cho hai người triển khai độc lập. Nếu họ có thể tạo ra hai kết quả khác nhau mà cả hai đều có lý do hợp lý để cho rằng mình tuân thủ yêu cầu, đặc tả vẫn còn điểm chưa rõ. Có thể giải quyết bằng cách bổ sung quy tắc, ví dụ hoặc một điều kiện kiểm tra.

## 9. Kiểm thử đặc tả và hợp đồng

Kiểm thử nên xác minh các điều kiện được cam kết, thay vì chỉ lặp lại cấu trúc của một cách triển khai cụ thể.

**Kiểm thử theo ví dụ (example-based testing)** xác định đầu vào và kết quả mong đợi. Với truy vấn SQL, dữ liệu kiểm thử nên có hàng trùng, **NULL**, nhóm nhỏ hơn ngưỡng và nhóm đúng bằng ngưỡng. Với pipeline Stream, cần có đơn hàng đã thanh toán, chưa thanh toán, danh sách rỗng và giá trị ở biên. Các ví dụ này làm lộ ra cách diễn giải chưa thống nhất.

**Kiểm thử thuộc tính (property-based testing)** xác minh một mệnh đề trên nhiều đầu vào được sinh tự động. Ví dụ: tổng số tiền của danh sách đơn hàng đã thanh toán không được thay đổi chỉ vì thứ tự các đơn hàng đầu vào thay đổi, nếu hợp đồng không quy định thứ tự có ý nghĩa.

**Kiểm thử quan hệ (metamorphic testing)** kiểm tra quan hệ giữa nhiều lần chạy khi khó biết trước đáp án cho từng đầu vào. Ví dụ: thêm một đơn hàng chưa thanh toán vào đầu vào không được làm thay đổi tổng doanh thu của các đơn đã thanh toán.

**Kiểm thử bất biến và ràng buộc** xác minh mọi kết quả đều tuân thủ các điều kiện như mã duy nhất, số dư không âm hoặc không có hai cuộc họp chồng lấn trong cùng phòng. Với desired state, cần kiểm tra trạng thái thực tế có hội tụ và vẫn ổn định sau khi controller chạy lại.

Ngoài đường đi thành công, cần kiểm thử lỗi, timeout, dữ liệu thiếu, cập nhật đồng thời và khả năng thử lại nếu các tình huống này nằm trong phạm vi hợp đồng. Với hệ thống có tác dụng phụ, hãy kiểm tra cả trạng thái sau thành công lẫn trạng thái sau thất bại.

Một số dấu hiệu cho thấy đặc tả chưa đủ:

- Kết quả thay đổi giữa các lần chạy dù đầu vào không đổi, trong khi yêu cầu cần tính xác định.
- Kiểm thử phải dựa vào thứ tự tình cờ của hàng dữ liệu hoặc thứ tự xử lý song song.
- Nhiều nơi trong ứng dụng tự đặt quy tắc riêng cho **NULL**, dữ liệu trùng hoặc giá trị mặc định.
- Người dùng không biết thao tác đã hoàn tất, đang hội tụ hay thất bại một phần.
- Chỉ kiểm thử được bằng cách quan sát chi tiết nội bộ của một thuật toán cụ thể.

## 10. Những nhầm lẫn thường gặp

**Cho rằng khai báo đồng nghĩa với không có thuật toán.** Engine vẫn cần thuật toán để lập kế hoạch, tìm lời giải và thực thi. Điểm khác biệt là người viết mô tả điều kiện và kết quả, còn engine quyết định cách thực hiện trong phạm vi ngữ nghĩa được bảo đảm.

**Cho rằng đặc tả chỉ là mô tả đầu ra.** Một hợp đồng đầy đủ có thể bao gồm điều kiện đầu vào, lỗi, tính nhất quán, giới hạn thời gian, thứ tự, tính duy nhất và tác dụng phụ.

**Cho rằng kết quả hợp lệ đồng nghĩa với kết quả tối ưu.** Một lời giải thỏa mãn ràng buộc chưa chắc có chi phí thấp nhất. Muốn tối ưu, cần nêu rõ hàm mục tiêu và các tiêu chí ưu tiên.

**Cho rằng engine sẽ tự hiểu quy tắc nghiệp vụ.** SQL không tự biết doanh thu có bao gồm phí vận chuyển hay không; Stream không tự biết đơn hoàn tiền có được tính hay không; controller không tự biết một phần cập nhật có được xem là hoàn tất hay không. Những quy tắc này phải nằm trong đặc tả hoặc hợp đồng của thành phần liên quan.

**Cho rằng khai báo không gây tác dụng phụ.** Truy vấn đọc dữ liệu, lệnh cập nhật, pipeline gọi dịch vụ ngoài và controller điều chỉnh hạ tầng có mức tác động khác nhau. Cần xác định rõ hành động nào có thể thay đổi trạng thái, có thể lặp lại hay cần hoàn tác.

## 11. Kết luận

Đặc tả xác định miền kết quả được chấp nhận; hợp đồng phân chia điều kiện và trách nhiệm giữa bên gọi với bên thực thi. Đây là nền tảng để hiểu đúng lập trình khai báo: SQL mô tả dữ liệu cần truy xuất, Java Stream mô tả phép biến đổi, logic và constraint mô tả các mệnh đề phải thỏa mãn, còn desired state mô tả trạng thái mà hệ thống cần hội tụ.

Khi đặc tả làm rõ đầu vào, đầu ra, bất biến, trường hợp biên, lỗi và tác dụng phụ, engine có thể tự do lựa chọn chiến lược thực thi phù hợp mà vẫn giữ đúng cam kết. Người phát triển cũng có cơ sở để kiểm thử kết quả độc lập với chi tiết thuật toán, phát hiện yêu cầu mơ hồ và thay đổi cách triển khai mà không phá vỡ hợp đồng với người sử dụng.
