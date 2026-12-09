# Phần quyết định của người viết và phần được giao cho hệ thực thi

Lập trình khai báo bắt đầu bằng việc mô tả kết quả cần có, các quy tắc phải thỏa mãn hoặc trạng thái mong muốn. Người viết quyết định **ý nghĩa của yêu cầu**; hệ thực thi quyết định **cách thực hiện yêu cầu** trong phạm vi những cách vẫn giữ đúng ý nghĩa đó. Đây là sự phân chia trách nhiệm cốt lõi của declarative programming.

Sự phân chia này không có nghĩa người viết chỉ cần nêu một mong muốn mơ hồ rồi để máy tự đoán. Người viết vẫn phải xác định dữ liệu nào được xét, điều kiện nào phải đúng, kết quả được xem là hợp lệ ra sao, thứ tự nào có ý nghĩa và tác dụng phụ nào được phép. Khi các điểm đó đã rõ, hệ thực thi có thể chọn kế hoạch truy cập dữ liệu, cách duyệt, lịch chạy, mức song song hoặc cách hội tụ trạng thái.

## 1. Hai lớp quyết định

Có thể phân biệt hai câu hỏi:

- **Ta muốn điều gì đúng?** Đây là phần thuộc về người viết: kết quả, quy tắc, ràng buộc, quan hệ phụ thuộc và các bảo đảm quan sát được.
- **Làm thế nào để đạt điều đó?** Đây thường là phần thuộc về hệ thực thi: kế hoạch, thuật toán cụ thể, thứ tự thao tác không ảnh hưởng ngữ nghĩa, phân bổ tài nguyên và cơ chế thực hiện.

| Vấn đề | Người viết quyết định | Hệ thực thi quyết định |
|---|---|---|
| Ý nghĩa | Dữ liệu đầu vào, điều kiện, kết quả và quy tắc nghiệp vụ | Cách biểu diễn và xử lý các yêu cầu đó |
| Quan hệ | Bản ghi nào liên quan, tác vụ nào phụ thuộc tác vụ nào | Cách tổ chức phép nối, đồ thị phụ thuộc hoặc lịch chạy |
| Thứ tự | Thứ tự nào làm thay đổi kết quả hoặc hành vi quan sát được | Thứ tự thực tế khi có nhiều cách tương đương |
| Tài nguyên | Giới hạn, mục tiêu hiệu năng và yêu cầu vận hành | Chọn đường truy cập, cấu trúc thực thi, phân chia công việc |
| Trạng thái và lỗi | Trạng thái mong muốn, điều kiện hợp lệ, chính sách lỗi và tác dụng phụ | Cơ chế thử lại, đồng bộ, lập lịch và cập nhật để đáp ứng hợp đồng |

Ranh giới quan trọng là **quyền tự do lựa chọn của hệ thực thi chỉ tồn tại trong những phần mà ngữ nghĩa cho phép**. Nếu người viết yêu cầu kết quả được sắp xếp tăng dần, hệ thực thi phải bảo đảm thứ tự đó. Nếu không yêu cầu thứ tự và thứ tự không thuộc hợp đồng, hệ thực thi có thể chọn cách trả kết quả thuận tiện hơn.

Declarative programming vì vậy chuyển trọng tâm từ việc chỉ đạo từng bước sang việc xác định hợp đồng. Chất lượng của chương trình phụ thuộc nhiều vào độ rõ ràng và đầy đủ của hợp đồng đó.

## 2. Người viết cần quyết định điều gì?

### 2.1. Xác định kết quả có thể quan sát

Hãy mô tả kết quả bằng những điều có thể kiểm tra được. Ví dụ, “lấy các đơn hàng đã thanh toán, tính doanh thu theo khách hàng và chỉ giữ khách có doanh thu từ mười triệu đồng trở lên” rõ ràng hơn “xử lý danh sách đơn hàng”.

Một yêu cầu đủ rõ thường trả lời được:

- Phạm vi dữ liệu đầu vào là gì?
- Điều kiện nào xác định một phần tử hợp lệ?
- Kết quả gồm những trường hoặc trạng thái nào?
- Có quy tắc gộp, loại trùng hay ưu tiên nào không?
- Kết quả cần bảo đảm điều gì khi dữ liệu thiếu, trùng hoặc không hợp lệ?

Hệ thực thi không thể tự suy ra một quy tắc nghiệp vụ chưa được diễn đạt. Chẳng hạn, nếu hai bản ghi cùng thời điểm thì chọn bản ghi nào là quyết định nghiệp vụ; thuật toán sắp xếp không thể tự tạo ra quy tắc đó.

### 2.2. Khai báo ràng buộc và quan hệ

Người viết cần nêu những điều kiện mà mọi kết quả hợp lệ phải thỏa mãn. Với truy vấn dữ liệu, đó có thể là điều kiện lọc, phép nối và điều kiện nhóm. Với bài toán ràng buộc, đó có thể là miền giá trị, điều kiện loại trừ và mục tiêu tối ưu. Với cấu hình trạng thái mong muốn, đó có thể là số bản sao, phiên bản hoặc chính sách truy cập.

Cũng cần mô tả quan hệ phụ thuộc. Nếu tác vụ đóng gói chỉ được chạy sau khi kiểm thử thành công, quan hệ đó là một phần của yêu cầu. Nếu hai tác vụ độc lập, người viết thường không cần ép chúng chạy theo một thứ tự cố định.

### 2.3. Chỉ định thứ tự khi thứ tự có ý nghĩa

Không phải thứ tự nào cũng là chi tiết triển khai. Có ba trường hợp cần phân biệt:

1. **Thứ tự là một phần của kết quả.** Ví dụ, danh sách phải được xếp theo thời gian mới nhất trước.
2. **Thứ tự là một phần của quy tắc nghiệp vụ.** Ví dụ, áp dụng giảm giá trước rồi mới tính thuế, nếu quy tắc tính tiền yêu cầu như vậy.
3. **Thứ tự chỉ là cách thực hiện.** Ví dụ, đọc bảng nào trước trong một phép nối mà kết quả cuối cùng không thay đổi.

Người viết phải khai báo hai trường hợp đầu. Với trường hợp thứ ba, có thể để hệ thực thi lựa chọn. Việc vô tình dựa vào thứ tự không được bảo đảm là một lỗi thiết kế phổ biến.

### 2.4. Xác định tác dụng phụ và bảo đảm vận hành

Đọc dữ liệu, tính toán và thay đổi trạng thái có mức độ rủi ro khác nhau. Người viết cần làm rõ thao tác nào chỉ tạo kết quả, thao tác nào ghi dữ liệu, gửi thông điệp, gọi dịch vụ bên ngoài hoặc gây ra thay đổi không dễ hoàn tác.

Các quyết định như ranh giới giao dịch, tính lặp an toàn (idempotency), chính sách thử lại, xử lý xung đột và mức nhất quán thường phải được nêu rõ trong thiết kế. Hệ thực thi có thể cung cấp cơ chế để thực hiện chúng, nhưng không thể tự chọn thay cho nghiệp vụ khi nhiều chính sách khác nhau đều có thể hợp lệ.

## 3. Hệ thực thi được quyền quyết định điều gì?

Khi hợp đồng đã đủ rõ, hệ thực thi có thể lựa chọn nhiều chi tiết:

- **Kế hoạch thực thi:** chọn phép toán hoặc thuật toán cụ thể để tạo ra kết quả.
- **Đường truy cập dữ liệu:** dùng chỉ mục, quét dữ liệu, bộ nhớ đệm hoặc cách kết hợp dữ liệu phù hợp.
- **Lịch và mức song song:** chia công việc, phân bổ luồng hoặc tài nguyên, sắp lịch các tác vụ độc lập.
- **Cách duyệt và đánh giá:** trì hoãn tính toán, đánh giá từng phần hoặc tổ chức lại các phép toán khi ngữ nghĩa cho phép.
- **Cơ chế hội tụ:** so sánh trạng thái hiện tại với trạng thái mong muốn, rồi tạo hoặc cập nhật tài nguyên để giảm khác biệt.

Mức tự do này phụ thuộc vào công nghệ. Bộ tối ưu truy vấn SQL có thể thay đổi đáng kể kế hoạch vật lý. Java Stream cung cấp pipeline và cơ chế đánh giá lười; khi dùng xử lý song song, thư viện và runtime đảm nhiệm việc chia và phối hợp công việc. Bộ giải ràng buộc tìm nghiệm theo mô hình đã khai báo. Bộ điều khiển desired state liên tục quan sát và điều chỉnh trạng thái thực tế.

Không nên mặc định mọi DSL đều có cùng mức tự do. Một DSL có thể khai báo quan hệ và mục tiêu, nhưng cũng có thể chỉ là cú pháp khác để viết một chuỗi lệnh. Cần hiểu ngữ nghĩa và hợp đồng của engine cụ thể.

## 4. Cùng một cách phân chia trong các mô hình phổ biến

### 4.1. SQL: mô tả tập kết quả, để cơ sở dữ liệu chọn kế hoạch

Ví dụ, yêu cầu tính doanh thu theo khách hàng cho các đơn đã thanh toán:

~~~sql
SELECT
    customer_id,
    SUM(amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) >= 10000000
ORDER BY revenue DESC;
~~~

Người viết quyết định:

- Chỉ xét các đơn có **status = 'PAID'**.
- Gom nhóm theo **customer_id**.
- Tính tổng **amount** và lọc nhóm theo ngưỡng doanh thu.
- Trả kết quả theo doanh thu giảm dần.

Cơ sở dữ liệu quyết định cách thực hiện: quét toàn bảng hay dùng chỉ mục, chọn thứ tự nối các bảng nếu có phép nối, dùng hash aggregation hay sort aggregation, và khi nào cần sắp xếp kết quả. Nhiều kế hoạch vật lý có thể tạo ra cùng một tập kết quả.

**ORDER BY** là một phần quan trọng của hợp đồng: nếu bỏ nó, ứng dụng không được giả định các hàng luôn xuất hiện theo một thứ tự ổn định. Khi cần hiểu lựa chọn của cơ sở dữ liệu, có thể xem kế hoạch bằng **EXPLAIN** hoặc công cụ tương đương. Kế hoạch giúp đánh giá hiệu năng; thông thường không nên viết ứng dụng phụ thuộc vào một kế hoạch vật lý cố định nếu điều đó không phải yêu cầu rõ ràng.

SQL cũng cho phép thay đổi dữ liệu. Với **UPDATE**, **INSERT** hoặc **DELETE**, người viết phải xác định chính xác phạm vi bản ghi bị ảnh hưởng và các bảo đảm giao dịch cần có. Việc dùng cú pháp khai báo không làm tác dụng phụ biến mất.

### 4.2. Java Stream: mô tả pipeline xử lý phần tử

~~~java
List<String> names = orders.stream()
    .filter(Order::isPaid)
    .map(Order::customerName)
    .filter(Objects::nonNull)
    .distinct()
    .sorted()
    .toList();
~~~

Pipeline trên mô tả các điều kiện và phép biến đổi: giữ đơn đã thanh toán, lấy tên khách hàng, bỏ giá trị **null**, loại trùng và sắp xếp. Người viết xác định ý nghĩa của các phép toán và kết quả cần thu được.

Các phép toán trung gian như **filter** và **map** thường chưa chạy ngay. Việc đánh giá diễn ra khi có thao tác kết thúc như **toList()**. Cách duyệt và thời điểm đánh giá thuộc cơ chế của Stream. Nếu chuyển sang **parallelStream()** hoặc gọi **parallel()**, công việc có thể được chia cho nhiều luồng; khi đó các hàm xử lý nên tránh trạng thái dùng chung có thể bị tranh chấp.

Không nên dựa vào thứ tự gọi lambda hoặc tác dụng phụ bên trong lambda để điều khiển quy trình. Ví dụ, tăng một biến đếm dùng chung trong **map** có thể tạo ra kết quả sai hoặc khó dự đoán khi pipeline chạy song song. Nếu cần thứ tự phần tử, hãy dùng nguồn dữ liệu và phép toán có bảo đảm thứ tự phù hợp; **forEachOrdered** có thể được dùng khi cần giữ thứ tự xử lý ở bước kết thúc, nhưng nó cũng có thể hạn chế khả năng song song.

Stream có tính khai báo ở cách mô tả pipeline, nhưng không phải một bộ tối ưu tổng quát có quyền tùy ý đổi mọi phép toán. Người viết vẫn cần hiểu đặc tính của từng phép toán và hợp đồng của nguồn dữ liệu.

### 4.3. Logic và constraint: mô tả điều kiện để tìm nghiệm

Giả sử cần xếp ba công việc A, B, C vào ba khung giờ, mỗi công việc một khung riêng và A phải diễn ra trước C. Có thể mô tả mô hình ràng buộc bằng giả mã:

~~~text
slot(A) in {1, 2, 3}
slot(B) in {1, 2, 3}
slot(C) in {1, 2, 3}

all_different(slot(A), slot(B), slot(C))
slot(A) < slot(C)

solve satisfy
~~~

Người viết xác định miền giá trị và các điều kiện hợp lệ. Bộ giải tìm một cách gán giá trị thỏa mãn các điều kiện. Người viết không cần liệt kê từng bước thử khung giờ A, rồi B, rồi C.

Nếu có nhiều nghiệm, câu lệnh tìm một nghiệm bất kỳ không đồng nghĩa với việc có một nghiệm duy nhất hoặc luôn nhận cùng một nghiệm ở mọi lần chạy. Nếu cần nghiệm tốt nhất, phải khai báo hàm mục tiêu, chẳng hạn giảm tổng thời gian chờ. Nếu cần kết quả ổn định, cần xác định tiêu chí phá hòa hoặc bảo đảm bổ sung. Bộ giải chịu trách nhiệm tìm kiếm; người viết chịu trách nhiệm định nghĩa thế nào là nghiệm hợp lệ và thế nào là tốt nhất.

### 4.4. DSL và cấu hình desired state: mô tả quan hệ hoặc trạng thái đích

DSL (domain-specific language) cung cấp ngôn ngữ gần với một miền nghiệp vụ. Ví dụ, một DSL xây dựng có thể khai báo:

~~~text
task test depends_on compile
task package depends_on test
task publish depends_on package
~~~

Người viết nêu đồ thị phụ thuộc. Engine có thể chạy các tác vụ độc lập cùng lúc và chọn lịch thực thi phù hợp, miễn là quan hệ phụ thuộc được tôn trọng. Nếu DSL thay vào đó yêu cầu lần lượt gọi **run_compile()**, **run_test()** rồi **run_package()**, nó có thể mang ngữ nghĩa mệnh lệnh dù cú pháp trông giống cấu hình.

Với desired state, người viết mô tả trạng thái đích. Ví dụ dưới đây yêu cầu một Kubernetes Deployment có ba bản sao:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: example/api:v2
~~~

Người viết xác định tên tài nguyên, số bản sao, nhãn và phiên bản ảnh. Các thành phần trong control plane lập lịch, tạo hoặc thay thế Pod và tiếp tục đối chiếu trạng thái thực tế với cấu hình mong muốn. Người viết không cần ra lệnh tạo Pod thứ nhất, thứ hai rồi thứ ba.

Trạng thái thực tế có thể chưa đạt trạng thái đích ngay sau khi áp dụng cấu hình. Bộ điều khiển cần thời gian để hội tụ; tài nguyên có thể chưa sẵn sàng hoặc một lần cập nhật có thể thất bại. Vì vậy, ứng dụng vận hành cần quan sát trạng thái sẵn sàng, tiến độ rollout và lỗi, thay vì coi việc gửi cấu hình thành công là bằng chứng hệ thống đã đạt trạng thái mong muốn.

## 5. Cách xác định ranh giới trong một thiết kế

Có thể dùng quy trình sau khi thiết kế một truy vấn, pipeline, mô hình ràng buộc hoặc cấu hình:

1. **Viết kết quả cần đạt bằng điều kiện kiểm tra được.** Nêu rõ đầu vào, đầu ra và quy tắc nghiệp vụ.
2. **Liệt kê các ràng buộc bắt buộc.** Làm rõ điều kiện lọc, quan hệ phụ thuộc, giới hạn, trường hợp biên và tiêu chí tối ưu.
3. **Đánh dấu những thứ tự có ý nghĩa.** Chỉ yêu cầu thứ tự khi nó ảnh hưởng đến kết quả hoặc hành vi được quan sát.
4. **Xác định tác dụng phụ và chính sách lỗi.** Nêu nơi ghi dữ liệu, ranh giới giao dịch, cách xử lý thử lại, xung đột và thao tác lặp.
5. **Kiểm tra hợp đồng và hành vi thực thi.** Kiểm thử kết quả hoặc nghiệm, sau đó dùng kế hoạch truy vấn, log, trace và chỉ số vận hành để đánh giá hiệu năng, độ ổn định và khả năng hội tụ.

Mỗi loại engine có cách kiểm tra khác nhau:

| Mô hình | Kiểm tra ý nghĩa | Kiểm tra cách thực thi |
|---|---|---|
| SQL | Tập hàng, giá trị, nhóm, thứ tự và hành vi giao dịch | **EXPLAIN**, chỉ số, thời gian truy vấn và mức sử dụng tài nguyên |
| Java Stream | Kết quả pipeline, xử lý phần tử biên và tính đúng khi chạy song song | Đo thời gian, bộ nhớ, tranh chấp luồng và đặc tính nguồn dữ liệu |
| Logic/constraint | Nghiệm có thỏa mọi ràng buộc và mục tiêu không | Thời gian tìm nghiệm, số nghiệm, giới hạn tìm kiếm và hành vi khi vô nghiệm |
| DSL/build graph | Các quan hệ phụ thuộc và kết quả của từng tác vụ | Lịch chạy, mức song song, cache và xử lý tác vụ thất bại |
| Desired state | Cấu hình đích và các điều kiện sẵn sàng | Tiến độ hội tụ, rollout, sự kiện, trạng thái lỗi và khả năng phục hồi |

Một kiểm thử tốt tách biệt **đúng về ý nghĩa** với **đạt yêu cầu vận hành**. Truy vấn có thể trả đúng kết quả nhưng chạy quá chậm. Bộ điều khiển có thể nhận cấu hình hợp lệ nhưng không hội tụ vì thiếu tài nguyên. Pipeline có thể đúng khi chạy tuần tự nhưng sai khi chạy song song do hàm xử lý có tác dụng phụ. Cả hai mặt đều cần được đánh giá.

## 6. Những lỗi thường gặp khi phân chia trách nhiệm

- **Mô tả thiếu điều kiện:** Người viết bỏ qua cách xử lý giá trị thiếu, dữ liệu trùng hoặc trường hợp hòa. Engine phải thực hiện theo mặc định của nó, có thể khác kỳ vọng nghiệp vụ.
- **Giả định thứ tự ngầm:** Chương trình dựa vào thứ tự hàng SQL, thứ tự duyệt collection hoặc thứ tự hoàn thành tác vụ dù hợp đồng không bảo đảm điều đó.
- **Đưa tác dụng phụ vào biểu thức khai báo:** Lambda thay đổi biến dùng chung, hàm tính toán ghi dữ liệu hoặc quy tắc có hành vi phụ thuộc thứ tự khiến kết quả khó kiểm soát.
- **Ràng buộc quá mức:** Ép các tác vụ độc lập chạy tuần tự hoặc yêu cầu một kế hoạch vật lý cụ thể mà không có lý do nghiệp vụ, làm mất cơ hội tối ưu.
- **Nhầm trạng thái đích với trạng thái hiện tại:** Gửi cấu hình mong muốn không đồng nghĩa tài nguyên đã sẵn sàng; cần theo dõi quá trình hội tụ.
- **Giao quyết định nghiệp vụ cho engine:** Chọn bản ghi thắng khi xung đột, chọn nghiệm tốt nhất hoặc quyết định có thử lại một thao tác không an toàn là những chính sách cần được thiết kế rõ.

Khi một quy trình đòi hỏi thứ tự chính xác, nhiều bước có tác dụng phụ hoặc quyết định phụ thuộc vào kết quả của bước trước, một phần điều phối mệnh lệnh có thể phù hợp hơn. Ví dụ, truy vấn SQL có thể khai báo tập hóa đơn cần thu tiền, nhưng việc gọi cổng thanh toán cần một quy trình rõ ràng về khóa idempotency, giao dịch, timeout và thử lại. Có thể kết hợp phần khai báo để xác định *việc nào cần làm* với phần điều phối để kiểm soát *cách thực hiện các tác dụng phụ*.

## 7. Nguyên tắc ghi nhớ

Người viết sở hữu ý nghĩa: kết quả, quy tắc, ràng buộc, thứ tự có ý nghĩa và chính sách tác dụng phụ. Hệ thực thi sở hữu chiến lược: kế hoạch, lịch, cách phân chia công việc và cơ chế đạt trạng thái đó.

Một thiết kế khai báo tốt cho hệ thực thi đủ thông tin để không phải đoán nghiệp vụ, đồng thời để lại đủ không gian cho engine lựa chọn cách thực hiện hiệu quả. Khi cần kiểm soát một chi tiết, hãy xác định rõ chi tiết đó có ảnh hưởng đến tính đúng đắn, khả năng quan sát hay yêu cầu vận hành hay chỉ là thói quen về cách triển khai.
