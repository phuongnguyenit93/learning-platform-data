# Tác dụng phụ có thể quan sát và giới hạn của phép thay thế tương đương

Trong lập trình khai báo, người viết mô tả kết quả, quy tắc hoặc trạng thái mong muốn; engine được quyền chọn cách thực thi khi cách chọn đó vẫn tuân thủ ngữ nghĩa đã khai báo. Vì vậy, một phép tối ưu hoặc refactor chỉ an toàn khi nó giữ nguyên những gì chương trình cam kết với môi trường xung quanh.

Hai biểu thức có thể tạo cùng một giá trị trong một ví dụ nhưng vẫn không thể thay thế cho nhau. Chúng có thể ghi dữ liệu khác nhau, phát ra số thông điệp khác nhau, ném ngoại lệ ở thời điểm khác, dừng ở thời điểm khác hoặc trả kết quả theo thứ tự khác. Những khác biệt mà chương trình gọi, người dùng, hệ thống khác hoặc người vận hành có thể quan sát được là trọng tâm khi đánh giá tính tương đương.

Bài này làm rõ khái niệm tác dụng phụ có thể quan sát, các mức tương đương thường gặp và những giới hạn cần nhớ khi tối ưu SQL, Java Stream, logic/constraint, DSL và cấu hình desired state.

## 1. Thế nào là tác dụng phụ có thể quan sát?

Một phép tính thường được hình dung như việc nhận đầu vào và trả về đầu ra. Với hàm thuần, cùng một đầu vào luôn cho cùng một kết quả, và việc gọi hàm không làm thay đổi trạng thái bên ngoài. Ví dụ:

~~~java
int square(int x) {
    return x * x;
}
~~~

Với square(4), kết quả luôn là 16. Gọi hàm không ghi file, sửa biến toàn cục, gửi mạng hay thay đổi đối tượng mà nơi gọi có thể quan sát.

Ngược lại, một thao tác có tác dụng phụ khi nó tương tác với trạng thái hoặc môi trường ngoài giá trị trả về. Ví dụ:

~~~java
int charge(Account account, int amount) {
    account.balance -= amount;
    auditLog("charged " + amount);
    return account.balance;
}
~~~

Ngoài giá trị trả về, thao tác này còn thay đổi số dư và ghi log. Nếu chỉ nhìn vào số dư cuối cùng mà bỏ qua log, ta có thể kết luận nhầm rằng hai cách triển khai tương đương.

Những hành vi sau thường có thể quan sát được:

- **Giá trị trả về:** dữ liệu, tập kết quả, nghiệm hoặc trạng thái cuối cùng.
- **Thay đổi trạng thái:** cập nhật cơ sở dữ liệu, biến dùng chung, file, tài nguyên hoặc cấu hình.
- **Tương tác bên ngoài:** gửi HTTP request, phát sự kiện, gửi email, ghi log, xuất thông điệp lên queue.
- **Ngoại lệ và lỗi:** loại lỗi, điều kiện phát sinh, việc lỗi có bị bắt hay không và tác động đã xảy ra trước khi lỗi xuất hiện.
- **Thứ tự và số lần thực hiện:** thứ tự phần tử, thứ tự sự kiện, số lần gọi hàm hoặc số lần cập nhật.
- **Tiến triển và kết thúc:** chương trình có kết thúc hay bị treo, có trả nghiệm hay báo vô nghiệm, có dừng sớm hay xử lý hết đầu vào.

Thời gian chạy và mức dùng tài nguyên cũng có thể trở thành hành vi quan sát được nếu chúng nằm trong hợp đồng vận hành, chẳng hạn SLA, timeout hoặc giới hạn bộ nhớ. Tuy nhiên, không phải mọi chênh lệch vài mili giây đều làm thay đổi ngữ nghĩa chức năng. Cần phân biệt hợp đồng về kết quả với yêu cầu hiệu năng và vận hành.

Một chi tiết chỉ có thể xem là không quan trọng khi không có bên quan sát hợp lệ nào được phép dựa vào nó. Nếu một hệ thống khác đọc log, phụ thuộc thứ tự sự kiện hoặc nhận thông điệp từ thao tác, những chi tiết đó đã nằm trong phạm vi cần xét.

## 2. Tương đương không chỉ có một mức

Khi nói hai biểu thức hoặc hai cách triển khai tương đương, cần nói rõ đang so sánh điều gì.

### 2.1. Tương đương về giá trị

Hai biểu thức tương đương về giá trị nếu chúng trả cùng kết quả cho mọi đầu vào thuộc phạm vi đã xác định.

Ví dụ, với số nguyên không bị tràn theo ngữ nghĩa đang xét:

~~~text
x + 0
x
~~~

có cùng giá trị. Nhưng nếu biểu thức được mở rộng thêm lời gọi hàm có tác dụng phụ, việc bỏ lời gọi đó có thể làm thay đổi hành vi.

Tương đương về giá trị thường là mức dễ kiểm tra nhất, nhưng chưa đủ cho chương trình có trạng thái hoặc tương tác bên ngoài.

### 2.2. Tương đương về trạng thái cuối

Hai cách thực hiện tương đương về trạng thái cuối nếu sau khi hoàn tất, trạng thái mà ta quan tâm giống nhau.

Ví dụ, hai quy trình có thể đều đưa một cấu hình máy chủ về ba bản sao đang chạy. Tuy nhiên, một quy trình có thể tạo rồi xóa Pod nhiều lần, còn quy trình kia chỉ cập nhật một lần. Trạng thái cuối giống nhau nhưng sự kiện, thời gian gián đoạn và chi phí khác nhau.

Do đó, cần xác định rõ trạng thái nào được đem ra so sánh và có tính đến trạng thái trung gian hay không.

### 2.3. Tương đương về dấu vết thực thi

Dấu vết (trace) là chuỗi hành vi có thể quan sát trong quá trình thực hiện, chẳng hạn:

~~~text
đọc tài khoản
kiểm tra hạn mức
ghi giao dịch
phát sự kiện PaymentCompleted
trả kết quả
~~~

Hai quy trình có thể có cùng kết quả cuối nhưng khác dấu vết: một quy trình phát sự kiện trước khi ghi giao dịch, quy trình kia ghi giao dịch trước. Nếu hệ thống tiêu thụ sự kiện ngay khi nhận, thứ tự này có ý nghĩa.

Tương đương về dấu vết đòi hỏi những quan sát được bảo đảm phải giống nhau, có thể bao gồm nội dung, số lượng và thứ tự sự kiện. Trong hệ thống đồng thời, ta cũng cần phân biệt thứ tự bắt buộc với những thứ tự khác nhau nhưng đều được hợp đồng cho phép.

### 2.4. Tương đương theo ngữ cảnh

Một cách diễn đạt chặt chẽ hơn là **tương đương theo ngữ cảnh** (contextual equivalence). Hai biểu thức tương đương theo ngữ cảnh nếu khi thay biểu thức này bằng biểu thức kia trong mọi ngữ cảnh được phép, không có bên quan sát nào phân biệt được chúng theo hợp đồng đã chọn.

Có thể hình dung:

~~~text
Context[expression A]  và  Context[expression B]
              |
              v
     So sánh các quan sát hợp lệ
              |
       Không phân biệt được
              |
              v
       Tương đương theo ngữ cảnh
~~~

Trong thực tế, không nhất thiết phải chứng minh cho mọi chương trình có thể tưởng tượng. Ta xác định ranh giới hệ thống, loại quan sát được bảo đảm và các giả định đầu vào, sau đó kiểm tra việc thay thế trong phạm vi đó.

Ví dụ, nếu API chỉ cam kết trả về một tập kết quả không có thứ tự, hai truy vấn trả cùng các hàng và cùng số lần xuất hiện có thể được xem là tương đương dù thứ tự nội bộ khác nhau. Nếu API cam kết danh sách đã sắp xếp, thứ tự trở thành một phần của hợp đồng và phải được bảo toàn.

## 3. Điều kiện để thay thế một biểu thức an toàn

Phép thay thế an toàn phụ thuộc vào ngữ nghĩa của ngôn ngữ và môi trường thực thi. Có thể bắt đầu bằng các câu hỏi sau:

1. **Đầu ra có giống nhau với mọi đầu vào hợp lệ không?** Cần xét cả giá trị biên, dữ liệu rỗng, giá trị thiếu và kiểu dữ liệu đặc biệt.
2. **Ngoại lệ và khả năng kết thúc có được giữ nguyên không?** Một biểu thức có thể ném lỗi, treo hoặc không có kết quả trong khi biểu thức còn lại kết thúc bình thường.
3. **Tác dụng phụ có giống nhau không?** So sánh trạng thái bị sửa, số lần gọi dịch vụ, thông điệp và log.
4. **Thứ tự quan sát được có được giữ nguyên không?** Đặc biệt quan trọng với giao dịch, stream có thứ tự, sự kiện và xử lý đồng thời.
5. **Các giả định của engine có còn đúng không?** Tối ưu có thể dựa vào hàm thuần, đầu vào ổn định, phụ thuộc được khai báo đầy đủ hoặc phép toán có tính kết hợp.
6. **Yêu cầu vận hành có còn được đáp ứng không?** Một cách tính đúng nhưng vượt timeout hoặc tiêu thụ quá nhiều bộ nhớ có thể không đáp ứng hợp đồng dịch vụ.

Một nguyên tắc hữu ích là: chỉ được đổi thứ tự, gộp, loại bỏ, lặp lại hoặc trì hoãn một phép toán khi các hành vi mà nó có thể làm lộ ra đều được bảo toàn hoặc nằm ngoài hợp đồng.

### 3.1. Hàm thuần giúp mở rộng quyền biến đổi

Một hàm thuần không thay đổi trạng thái bên ngoài và kết quả chỉ phụ thuộc vào đầu vào. Với các hàm như vậy, engine hoặc người viết thường có nhiều tự do hơn để:

- Tính trước một kết quả và dùng lại (memoization).
- Tính toán lười khi kết quả thực sự cần thiết.
- Gộp các phép biến đổi tương thích.
- Đổi thứ tự các phép tính độc lập khi phép biến đổi vẫn bảo toàn kết quả.
- Chia phép tính thành nhiều phần để xử lý song song nếu phép gộp có tính chất phù hợp.

Ví dụ, nếu normalize là hàm thuần và luôn kết thúc, có thể tính trước normalize(value) một lần rồi dùng kết quả đó ở nhiều nơi mà không làm thay đổi tác dụng phụ nào.

### 3.2. Tính lặp an toàn không đồng nghĩa với không có tác dụng phụ

Một thao tác idempotent cho cùng một kết quả trạng thái khi thực hiện một lần hoặc nhiều lần theo điều kiện đã xác định. Ví dụ, đặt cấu hình replicas = 3 nhiều lần có thể giữ cùng trạng thái mong muốn.

Nhưng thao tác vẫn có thể tạo log, phát sự kiện, gọi API hoặc tiêu thụ tài nguyên mỗi lần được yêu cầu. Vì vậy:

- **Thuần (pure):** không có tác dụng phụ quan sát được và kết quả phụ thuộc vào đầu vào.
- **Idempotent:** lặp lại thao tác không làm thay đổi thêm trạng thái được xét sau lần đầu.
- **Deterministic:** cùng điều kiện đầu vào và môi trường liên quan tạo cùng hành vi/kết quả theo mô hình đang xét.

Ba khái niệm này có liên quan nhưng không thể dùng thay thế cho nhau. Một HTTP PUT đặt trạng thái tài nguyên có thể idempotent về trạng thái cuối nhưng vẫn ghi nhận nhiều request. Một hàm có thể deterministic nhưng vẫn sửa biến toàn cục. Một hàm thuần thường deterministic trong cùng ngữ cảnh đánh giá, nhưng tính deterministic của cả hệ thống còn phụ thuộc vào nguồn dữ liệu và môi trường.

## 4. SQL: tối ưu đại số phải tôn trọng ngữ nghĩa SQL

Cơ sở dữ liệu quan hệ có thể biến đổi truy vấn để chọn kế hoạch thực thi hiệu quả. Các phép đẩy điều kiện lọc xuống gần nguồn dữ liệu, đổi thứ tự phép nối hoặc chọn cách nhóm khác nhau thường hữu ích. Tuy nhiên, SQL có những đặc điểm khiến phép biến đổi đại số đơn giản không phải lúc nào cũng hợp lệ.

### 4.1. Di chuyển điều kiện qua LEFT JOIN có thể đổi kết quả

Xét truy vấn tìm khách hàng và các đơn đã thanh toán:

~~~sql
SELECT c.id, o.id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
WHERE o.status = 'PAID';
~~~

Điều kiện ở WHERE được áp dụng sau phép nối. Với khách hàng không có đơn phù hợp, các cột của o là NULL; điều kiện o.status = 'PAID' không đúng nên hàng đó bị loại.

Nếu chuyển điều kiện vào ON:

~~~sql
SELECT c.id, o.id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
   AND o.status = 'PAID';
~~~

kết quả giữ lại cả khách hàng chưa có đơn đã thanh toán, với các cột đơn hàng là NULL. Hai truy vấn có thể trông gần giống nhau nhưng không tương đương vì vị trí điều kiện làm thay đổi ý nghĩa của outer join.

### 4.2. NULL và ba giá trị logic

Trong SQL, điều kiện có thể nhận TRUE, FALSE hoặc UNKNOWN. NULL = NULL không trả về TRUE; kết quả là UNKNOWN. Trong mệnh đề WHERE, chỉ hàng có điều kiện TRUE được giữ lại.

Vì vậy, thay:

~~~sql
WHERE amount <> 0
~~~

bằng một biểu thức khác cần xét cả trường hợp amount IS NULL. Không thể mặc định logic SQL giống logic hai giá trị trong toán học hoặc trong một ngôn ngữ lập trình thông thường.

### 4.3. SQL dùng bag semantics và không bảo đảm thứ tự nếu thiếu ORDER BY

Kết quả truy vấn SQL thường có ngữ nghĩa đa tập (bag/multiset): cùng một hàng có thể xuất hiện nhiều lần. Do đó:

~~~sql
SELECT customer_id FROM orders
UNION ALL
SELECT customer_id FROM archived_orders;
~~~

không tương đương với UNION nếu có hàng trùng, vì UNION loại trùng còn UNION ALL giữ lại số lần xuất hiện.

Ngoài ra, nếu không có ORDER BY, ứng dụng không được dựa vào thứ tự các hàng. Kế hoạch thực thi thay đổi có thể làm thứ tự trả về thay đổi dù tập hàng và số lần xuất hiện không đổi. Kết hợp LIMIT hoặc phân trang mà không có thứ tự ổn định còn có thể khiến các lần đọc trả về những tập con khác nhau.

### 4.4. Hàm không thuần làm giới hạn phép tối ưu rõ hơn

Các hàm đọc thời gian hiện tại, số ngẫu nhiên, sequence hoặc hàm do người dùng định nghĩa có thể phụ thuộc trạng thái bên ngoài. Nếu hàm có tác dụng phụ, việc engine gọi ít hơn, nhiều hơn hoặc theo thứ tự khác có thể làm thay đổi hành vi.

Không nên dựa vào thứ tự đánh giá các biểu thức trong SQL để điều khiển quy trình. Ví dụ, đừng đặt thao tác ghi dữ liệu vào một hàm được gọi từ mệnh đề WHERE rồi giả định rằng hàm sẽ chạy đúng một lần cho mỗi hàng theo một thứ tự nhất định. Cơ sở dữ liệu được quyền chọn kế hoạch trong giới hạn ngữ nghĩa SQL và hợp đồng của hàm.

Khi tối ưu truy vấn, hãy kiểm tra kết quả dưới dạng đa tập, giá trị NULL, thứ tự được yêu cầu và các hàm có trạng thái. Dùng EXPLAIN để hiểu kế hoạch; dùng kiểm thử dữ liệu đại diện để xác nhận ngữ nghĩa sau khi thay đổi.

## 5. Java Stream: lazy evaluation và side effect

Java Stream mô tả một pipeline gồm nguồn dữ liệu, phép toán trung gian và thao tác kết thúc. Phần lớn phép toán trung gian được đánh giá lười. Vì thế, không thể giả định rằng viết một bước trong pipeline đồng nghĩa bước đó chắc chắn chạy trên mọi phần tử.

### 5.1. Short-circuit làm thay đổi số phần tử được xử lý

~~~java
Optional<Integer> firstPositive = numbers.stream()
    .map(n -> {
        audit(n);
        return n;
    })
    .filter(n -> n > 0)
    .findFirst();
~~~

findFirst() có thể dừng khi tìm được phần tử dương đầu tiên. Vì vậy, audit(n) không nhất thiết được gọi cho mọi phần tử trong numbers. Nếu thay findFirst() bằng toList() rồi lấy phần tử đầu tiên, pipeline có thể xử lý toàn bộ nguồn và tạo ra nhiều log hơn.

Hai cách có thể trả cùng phần tử đầu tiên với một nguồn dữ liệu phù hợp, nhưng không tương đương về số lần gọi audit. Nếu log là hành vi cần bảo đảm, không nên giấu nó trong một bước trung gian của pipeline rồi dựa vào việc bước đó luôn được thực hiện.

### 5.2. Không dùng peek hoặc lambda trung gian để bảo đảm tác dụng phụ

peek hữu ích để quan sát pipeline trong lúc gỡ lỗi, nhưng không nên dùng làm cơ chế nghiệp vụ như ghi audit, gửi thông điệp hoặc cập nhật trạng thái. Một số pipeline có thể được tối ưu để tránh thực hiện các bước trung gian không ảnh hưởng đến kết quả cuối. Thao tác kết thúc ngắn mạch cũng có thể không tiêu thụ hết nguồn.

Các hàm truyền vào Stream nên không can thiệp vào nguồn dữ liệu và nên tránh trạng thái dùng chung có thể thay đổi trong quá trình xử lý. Khi cần thu thập dữ liệu, hãy dùng collect với collector phù hợp; khi cần thực hiện tác dụng phụ có chủ đích, hãy đặt nó ở bước điều phối rõ ràng và xác định chính sách lỗi, thứ tự và số lần thực hiện.

### 5.3. Song song làm lộ giả định về thứ tự và trạng thái dùng chung

~~~java
List<Integer> results = numbers.parallelStream()
    .map(n -> n * 2)
    .toList();
~~~

Nếu phép biến đổi thuần và nguồn có thứ tự, kết quả của toList() giữ encounter order của stream. Tuy nhiên, các hàm có thể được gọi trên nhiều luồng và thời điểm thực hiện không theo thứ tự tuần tự.

Ví dụ sau không an toàn:

~~~java
List<Integer> output = new ArrayList<>();

numbers.parallelStream()
    .forEach(n -> output.add(n * 2));
~~~

ArrayList không hỗ trợ nhiều luồng ghi đồng thời theo cách này. Kết quả có thể sai hoặc gây lỗi. Ngay cả khi dùng một collection đồng bộ, thứ tự thêm phần tử cũng có thể khác thứ tự nguồn. Nếu thứ tự là yêu cầu, hãy dùng thao tác có bảo đảm encounter order như forEachOrdered hoặc collector phù hợp.

### 5.4. Đổi thứ tự map và filter cần điều kiện

Xét hai pipeline:

~~~java
stream.map(this::normalize)
      .filter(this::isValid)
~~~

và:

~~~java
stream.filter(this::isValid)
      .map(this::normalize)
~~~

Không thể tự động hoán đổi hai bước. Kết quả chỉ có thể giống nhau nếu điều kiện lọc trước và sau chuẩn hóa chọn cùng phần tử, phép chuẩn hóa không có tác dụng phụ và các phép toán xử lý lỗi/giá trị đặc biệt theo cách tương thích. Nếu chuẩn hóa biến chuỗi chỉ chứa khoảng trắng thành chuỗi rỗng, điều kiện hợp lệ có thể cho kết quả khác trước và sau chuẩn hóa.

Đây là ví dụ cho thấy phép biến đổi pipeline phải dựa vào tính chất của hàm và miền dữ liệu, không chỉ dựa vào hình thức của các phép toán.

## 6. Logic và constraint: nghiệm giống nhau chưa chắc hành vi giống nhau

Trong lập trình logic và constraint, người viết mô tả quan hệ, miền giá trị và điều kiện hợp lệ. Bộ giải có thể dùng tìm kiếm, lan truyền ràng buộc, quay lui hoặc chiến lược heuristic để tìm nghiệm.

Nếu hai mô hình có cùng tập nghiệm, chúng có thể tương đương về tập nghiệm. Nhưng nếu chương trình chỉ yêu cầu một nghiệm đầu tiên, thứ tự tìm kiếm trở thành điều có thể quan sát:

- Mô hình A có thể trả nghiệm (x=1, y=9).
- Mô hình B có thể trả nghiệm (x=2, y=8).
- Cả hai đều thỏa ràng buộc và có cùng giá trị mục tiêu.

Nếu hợp đồng chỉ yêu cầu một nghiệm hợp lệ, khác biệt này có thể chấp nhận được. Nếu người dùng phụ thuộc vào nghiệm được trả đầu tiên hoặc thứ tự liệt kê, hai mô hình chưa chắc thay thế được.

Tương tự, khi có nhiều nghiệm tối ưu cùng chi phí, chỉ khai báo hàm mục tiêu có thể chưa xác định một nghiệm duy nhất. Nếu cần kết quả ổn định, cần bổ sung quy tắc phá hòa (tie-break), thứ tự ưu tiên hoặc tiêu chí phụ.

Không nên đặt tác dụng phụ vào hàm kiểm tra ràng buộc hoặc hàm mục tiêu. Bộ giải có thể gọi lại các hàm này nhiều lần, theo thứ tự khác nhau hoặc trong quá trình quay lui. Ghi log nghiệp vụ, gửi request hay tăng bộ đếm trong hàm ràng buộc sẽ khiến kết quả phụ thuộc vào chiến lược tìm kiếm. Hãy giữ phần mô tả mô hình thuần nhất có thể và thực hiện tác dụng phụ sau khi đã nhận được nghiệm được chấp nhận.

## 7. DSL, build graph và desired state

### 7.1. Build graph và cache phụ thuộc vào khai báo đầu vào đầy đủ

Một build engine có thể chạy các tác vụ độc lập song song và bỏ qua tác vụ khi đầu ra đã được cache. Điều đó chỉ an toàn nếu đầu ra thực sự được xác định bởi các đầu vào đã khai báo và các phụ thuộc được mô tả đầy đủ.

Giả sử tác vụ biên dịch đọc thêm biến môi trường FEATURE_FLAG, nhưng biến này không được khai báo là đầu vào. Build engine có thể dùng kết quả cache từ lần chạy trước dù giá trị biến đã thay đổi. Tương tự, nếu tác vụ âm thầm đọc một file cấu hình hoặc ghi vào thư mục dùng chung, engine có thể lập lịch song song hoặc bỏ qua tác vụ theo giả định sai.

Để bảo toàn ngữ nghĩa, cần khai báo các phụ thuộc có ảnh hưởng đến đầu ra, tách đầu ra của các tác vụ độc lập và tránh dựa vào thứ tự tình cờ. Nếu một tác vụ có tác dụng phụ bên ngoài như phát hành gói hoặc gửi thông báo, không nên coi nó như một phép tính có thể tự do cache hoặc chạy lại nếu chưa có chính sách rõ ràng.

### 7.2. Bộ điều khiển desired state thường reconcile nhiều lần

Trong hệ thống desired state, người viết mô tả trạng thái đích. Controller quan sát trạng thái hiện tại, tính phần chênh lệch rồi thực hiện điều chỉnh. Quá trình này lặp lại để hệ thống hội tụ.

Một lần reconcile có thể bị gián đoạn hoặc được gọi lại vì timeout, sự kiện mới hay trạng thái chưa ổn định. Vì vậy, thao tác điều khiển cần được thiết kế để lặp lại an toàn: kiểm tra trạng thái trước khi tạo, cập nhật theo khóa ổn định, dùng cơ chế chống trùng cho thao tác bên ngoài và lưu tiến độ khi cần.

Tuy nhiên, hai cách triển khai có cùng trạng thái cuối vẫn có thể tạo ra số lần cập nhật, sự kiện hoặc rollout khác nhau. Nếu một lần reconcile gửi thông báo mỗi khi chạy, controller có thể gửi thông báo lặp dù trạng thái mong muốn không đổi. Nếu thông báo là một phần của hợp đồng, cần lưu dấu đã phát hoặc thiết kế một luồng sự kiện có khả năng khử trùng lặp.

### 7.3. Cú pháp khai báo không tự bảo đảm ngữ nghĩa khai báo

Một DSL có thể trông như cấu hình nhưng bên dưới vẫn gọi các thao tác theo thứ tự cố định. Ngược lại, một API dạng lệnh có thể mô tả một trạng thái đích và để controller tự hội tụ.

Vì vậy, khi đánh giá một phép thay thế, hãy hỏi engine thực sự bảo đảm điều gì: tác vụ có thể chạy lại không, có được bỏ qua nhờ cache không, thứ tự có được giữ không, hàm có thể được gọi nhiều lần không và lỗi giữa chừng được phục hồi như thế nào. Tên gọi hoặc hình thức cú pháp không đủ để kết luận hai cách triển khai tương đương.

## 8. Tác dụng phụ trong hệ thống đồng thời và phân tán

Trong một luồng tuần tự, ta thường quan sát được thứ tự gọi hàm. Khi có nhiều luồng hoặc nhiều dịch vụ, các hành vi có thể xen kẽ. Hai thao tác độc lập về mặt dữ liệu có thể chạy song song, nhưng nếu cùng ghi một tài nguyên hoặc phát sự kiện có thứ tự thì kết quả có thể phụ thuộc vào lịch chạy.

Ví dụ, hai yêu cầu cùng đọc số dư 100, sau đó mỗi yêu cầu trừ 80. Nếu không có cơ chế đồng bộ hoặc giao dịch phù hợp, cả hai có thể cùng thấy số dư đủ và tạo ra số dư âm. Việc đổi thứ tự hoặc tăng mức song song đã làm thay đổi kết quả quan sát được.

Một số kỹ thuật giúp xác định rõ hợp đồng:

- **Giao dịch và mức cô lập:** xác định các thao tác nào phải được nhìn như một đơn vị và những xung đột nào được phép.
- **Khóa hoặc compare-and-set:** bảo vệ cập nhật dựa trên trạng thái đã đọc.
- **Idempotency key và deduplication:** ngăn một yêu cầu được xử lý lặp gây tác dụng phụ trùng.
- **Outbox hoặc transactional messaging:** đồng bộ việc ghi trạng thái với việc phát sự kiện theo một cơ chế có thể phục hồi.
- **Ordering key hoặc partition:** xác định phạm vi nào cần giữ thứ tự khi xử lý thông điệp.
- **Retry policy:** quy định thao tác nào có thể thử lại, giới hạn số lần và cách xử lý kết quả không xác định sau timeout.

Timeout đặc biệt quan trọng: client có thể không biết server đã thực hiện thao tác hay chưa. Thử lại một request không idempotent có thể tạo tác dụng phụ hai lần. Đây là lý do hợp đồng của thao tác bên ngoài cần được thiết kế cùng với cơ chế retry.

## 9. Quy trình kiểm tra một phép thay thế hoặc tối ưu

Khi refactor, đổi engine hoặc bật tối ưu song song, có thể dùng quy trình sau:

### Bước 1: Viết rõ hợp đồng quan sát

Liệt kê kết quả cần có, trạng thái bị thay đổi, sự kiện được phát, thứ tự cần giữ, lỗi có thể xuất hiện và giới hạn vận hành. Đừng chỉ ghi “hai đoạn code trả cùng giá trị”.

### Bước 2: Xác định giả định của phép biến đổi

Ví dụ:

- Hàm có thuần và luôn kết thúc không?
- Đầu vào có thể chứa NULL, NaN, vô cực hoặc dữ liệu trùng không?
- Có phụ thuộc thứ tự encounter order không?
- Engine có thể gọi hàm nhiều lần, trì hoãn hoặc bỏ qua một bước không?
- Có tác vụ khác chạy đồng thời trên cùng trạng thái không?

Ghi rõ giả định giúp người review biết điều kiện nào phải được bảo vệ bằng code hoặc kiểm thử.

### Bước 3: Kiểm thử kết quả và tác dụng phụ

Không chỉ so sánh giá trị trả về. Có thể ghi nhận trạng thái trước/sau, số request, số sự kiện, log quan trọng, loại ngoại lệ và thứ tự các hành vi được bảo đảm. Dùng dữ liệu biên và trường hợp lỗi để phát hiện khác biệt mà dữ liệu bình thường không thể hiện.

### Bước 4: Kiểm thử dưới điều kiện thực thi khác nhau

Nếu engine hỗ trợ nhiều kế hoạch hoặc mức song song, hãy kiểm tra trong các chế độ liên quan. Với SQL, so sánh kết quả và kiểm tra kế hoạch. Với Stream, chạy tuần tự và song song khi đó là chế độ sản phẩm hỗ trợ. Với controller hoặc workflow, kiểm thử retry, gián đoạn và reconcile lặp.

### Bước 5: Đo hiệu năng riêng với tính đúng

Một phép thay thế có thể giữ nguyên ngữ nghĩa nhưng chạy chậm hơn hoặc dùng nhiều bộ nhớ hơn. Ngược lại, một cách chạy nhanh hơn có thể vi phạm thứ tự hoặc bỏ mất tác dụng phụ. Ghi nhận cả tính đúng và chỉ số vận hành để quyết định có chấp nhận thay đổi hay không.

Bảng sau giúp định hướng kiểm tra theo từng mô hình:

| Mô hình | Hành vi cần giữ | Rủi ro khi thay thế | Cách kiểm tra |
|---|---|---|---|
| SQL | Tập hàng và số lần xuất hiện, NULL, thứ tự được yêu cầu, giao dịch | Đổi outer join, bỏ trùng, đổi vị trí lọc, hàm không thuần | So sánh đa tập kết quả, kiểm thử NULL/trùng, xác nhận ORDER BY và giao dịch |
| Java Stream | Giá trị, encounter order khi có cam kết, ngoại lệ và tác dụng phụ cần thiết | Short-circuit, lazy evaluation, song song, lambda có trạng thái | So sánh kết quả, số lần gọi side effect, kiểm thử song song và dữ liệu biên |
| Logic/constraint | Tập nghiệm, nghiệm tối ưu và quy tắc phá hòa | Đổi thứ tự tìm kiếm, nghiệm đầu tiên, hàm ràng buộc có side effect | Kiểm tra tập nghiệm hoặc tính hợp lệ, objective và tính ổn định |
| DSL/build graph | Phụ thuộc, đầu ra và tác vụ bên ngoài | Cache thiếu input, chạy song song, bỏ qua hoặc chạy lại tác vụ | Khai báo input đầy đủ, kiểm thử cache, retry và thứ tự phụ thuộc |
| Desired state | Trạng thái đích, tiến độ hội tụ và sự kiện được cam kết | Reconcile lặp, cập nhật trùng, rollout hoặc thông báo lặp | Kiểm thử trạng thái trước/sau, retry, gián đoạn và deduplication |

## 10. Nguyên tắc kết luận

Phép thay thế tương đương luôn cần một ranh giới quan sát rõ ràng. Cùng giá trị trả về chưa đủ nếu chương trình còn thay đổi trạng thái, phát sự kiện, ném ngoại lệ, phụ thuộc thứ tự hoặc có thể được gọi lại. Cùng trạng thái cuối cũng chưa đủ nếu các bước trung gian có ý nghĩa với hệ thống khác.

Các engine khai báo có thể tối ưu mạnh vì chúng biết hợp đồng mà người viết đã mô tả. Nhưng quyền tối ưu chỉ tồn tại trong phạm vi hợp đồng đó. Hàm thuần, quan hệ phụ thuộc đầy đủ, quy tắc thứ tự rõ ràng và chính sách tác dụng phụ có chủ đích giúp engine có nhiều không gian thực thi hơn mà vẫn giữ được tính đúng đắn.

Khi xem xét một phép thay thế, hãy hỏi: **Ai có thể quan sát sự khác biệt, họ được phép dựa vào điều gì, và hợp đồng có yêu cầu bảo toàn điều đó không?** Trả lời được ba câu hỏi này sẽ giúp phân biệt một tối ưu an toàn với một thay đổi ngữ nghĩa bị che khuất dưới hình thức refactor.
