# Yêu cầu đầy đủ, yêu cầu thiếu và yêu cầu mâu thuẫn

Lập trình khai báo bắt đầu từ việc mô tả điều ta muốn hệ thống đạt được: một tập bản ghi, một lịch làm việc hợp lệ, một tập quy tắc nghiệp vụ hoặc một trạng thái triển khai. Engine đọc mô tả đó rồi truy vấn, biến đổi dữ liệu, tìm nghiệm hoặc điều chỉnh hệ thống. Vì vậy, chất lượng kết quả phụ thuộc trực tiếp vào chất lượng đặc tả. Engine có thể thực thi đúng các quy tắc đã viết nhưng vẫn tạo ra kết quả sai với mong muốn nếu đặc tả bỏ sót trường hợp, diễn đạt mơ hồ hoặc chứa các điều kiện không thể đồng thời thỏa mãn.

Ta cần phân biệt ba tình trạng. **Yêu cầu đầy đủ** xác định đủ hành vi cần thiết trong phạm vi đã chọn. **Yêu cầu thiếu** để lại trường hợp chưa được quyết định hoặc cho phép nhiều cách hiểu ngoài ý muốn. **Yêu cầu mâu thuẫn** đặt ra những điều kiện không thể cùng đúng trong một tình huống. Ba tình trạng này cần cách xử lý khác nhau: xác nhận phạm vi và tiêu chí, bổ sung quyết định còn thiếu, hoặc giải quyết xung đột trước khi yêu cầu engine thực thi.

## 1. Đặc tả là hợp đồng giữa ý định và engine

Một đặc tả khai báo thường có nhiều thành phần hơn một biểu thức điều kiện. Tùy bài toán, nó có thể bao gồm:

- **Miền dữ liệu:** những thực thể nào tồn tại, kiểu dữ liệu, đơn vị đo, phạm vi giá trị và quan hệ giữa chúng.
- **Điều kiện hợp lệ:** những quy tắc bắt buộc phải đúng với mọi kết quả được chấp nhận.
- **Kết quả mong muốn:** tập dữ liệu, trạng thái hoặc lời giải mà hệ thống cần tạo ra.
- **Mục tiêu ưu tiên:** tiêu chí cần tối ưu khi có nhiều lời giải hợp lệ, chẳng hạn giảm chi phí hoặc cân bằng tải.
- **Quy tắc biên và ngoại lệ:** cách xử lý dữ liệu thiếu, giá trị ngoài phạm vi, lỗi, thời gian, trùng lặp và các trường hợp đặc biệt.
- **Ngữ nghĩa thực thi:** cách hiểu toán tử, thứ tự, giá trị không xác định, tác dụng phụ và thời điểm cập nhật.

Ví dụ, câu “phân công nhân viên vào các ca trực” chưa đủ để tạo ra một lịch có thể sử dụng. Ta còn cần biết mỗi ca cần bao nhiêu người, kỹ năng nào là bắt buộc, một người có thể làm hai ca liên tiếp hay không, thời gian nghỉ tối thiểu, giới hạn giờ làm và cách xử lý khi không có đủ nhân sự.

Một đặc tả tốt là hợp đồng có thể kiểm tra. Người viết, người dùng và engine có thể cùng trả lời: đầu vào nào được chấp nhận, kết quả nào được xem là hợp lệ, trường hợp nào bị từ chối và hệ thống phải làm gì khi không thể tạo kết quả.

### Bốn thuộc tính không nên đánh đồng

| Thuộc tính | Câu hỏi | Ý nghĩa |
|---|---|---|
| Đầy đủ | Các trường hợp nằm trong phạm vi đã được quy định chưa? | Không bỏ ngỏ hành vi cần quyết định |
| Nhất quán | Các quy tắc có xung đột với nhau không? | Có thể cùng áp dụng các quy tắc mà không buộc một điều kiện vừa đúng vừa sai |
| Khả thỏa (satisfiable) | Có ít nhất một kết quả đáp ứng tất cả điều kiện bắt buộc không? | Engine có thể tìm được một lời giải hợp lệ cho đầu vào cụ thể |
| Xác định | Đặc tả có quy định một kết quả duy nhất khi cần hay không? | Tránh nhiều kết quả khác nhau cùng hợp lệ ngoài ý muốn |

Một đặc tả có thể nhất quán nhưng chưa đầy đủ: ví dụ quy định nhân viên phải đủ kỹ năng nhưng chưa nói cách chọn người khi có nhiều người phù hợp. Một đặc tả cũng có thể cho phép nhiều lời giải một cách có chủ đích, như bài toán lập lịch chỉ cần một lịch hợp lệ. Khi đó, tính xác định duy nhất không phải yêu cầu bắt buộc.

Tính khả thỏa còn phụ thuộc dữ liệu đầu vào. Một bộ quy tắc có thể nhất quán về mặt tổng quát nhưng không có nghiệm với dữ liệu của ngày hôm nay, chẳng hạn số ca cần người lớn hơn tổng năng lực nhân sự hiện có. Do đó, cần phân biệt lỗi trong bộ quy tắc với tình huống cụ thể không thể đáp ứng quy tắc.

## 2. Khi nào yêu cầu được xem là đầy đủ?

Không có đặc tả nào phải mô tả mọi điều có thể xảy ra trong vũ trụ. “Đầy đủ” luôn được xét theo phạm vi, người dùng và mục tiêu đã thống nhất. Một đặc tả đủ dùng khi mọi trường hợp có ảnh hưởng đến hành vi cần thiết đều có quy tắc hoặc có quyết định rõ ràng rằng trường hợp đó nằm ngoài phạm vi.

### Xác định đầu vào, đầu ra và ranh giới

Hãy nêu rõ:

1. Đối tượng nào tham gia và mỗi thuộc tính có kiểu, đơn vị, miền giá trị gì?
2. Điều kiện nào bắt buộc đúng trước khi xử lý?
3. Hệ thống cần trả về dữ liệu, lời giải hay trạng thái nào?
4. Nếu không có lời giải hoặc dữ liệu không hợp lệ, hệ thống phải báo lỗi, bỏ qua, chờ bổ sung hay áp dụng một phương án dự phòng đã được phê duyệt?
5. Hành vi nào nằm ngoài phạm vi và thành phần nào chịu trách nhiệm xử lý?

Ví dụ, yêu cầu “tìm đơn hàng đủ điều kiện giao nhanh” cần xác định thế nào là đủ điều kiện: đơn đã thanh toán hay chỉ cần được xác nhận, hàng phải còn trong kho nào, địa chỉ nào được phục vụ, thời hạn giao được tính theo ngày làm việc hay ngày lịch, và thời điểm nào được dùng để kiểm tra tồn kho.

### Làm rõ các trường hợp biên

Các câu hỏi sau thường quyết định kết quả nhưng dễ bị bỏ qua:

- Giá trị bằng ngưỡng có được chấp nhận không? Dùng `>` hay `>=`?
- Khoảng thời gian có bao gồm thời điểm bắt đầu và kết thúc không?
- Dùng múi giờ nào? Thời gian lưu trữ và thời gian hiển thị có khác nhau không?
- Giá trị rỗng, `NULL`, trường bị thiếu và giá trị mặc định có ý nghĩa gì?
- Có cho phép bản ghi trùng không? Nếu có, trùng theo khóa nào?
- Kết quả có cần thứ tự ổn định không? Nếu hai phần tử bằng nhau thì tiêu chí phụ là gì?
- Nếu một bước thất bại, các bước trước đó có được giữ lại không?

Ví dụ, “đơn hàng từ 500.000 đồng được miễn phí giao hàng” chưa hoàn toàn rõ. Ta cần xác định ngưỡng tính trên tổng hàng hóa hay tổng sau giảm giá, có cộng phí dịch vụ hay không, và đơn đúng 500.000 đồng có được miễn phí hay không. Nếu không chốt, hai nhóm có thể viết hai biểu thức đều hợp lý theo cách hiểu riêng nhưng trả kết quả khác nhau.

### Phân biệt điều kiện bắt buộc và mục tiêu tối ưu

Trong bài toán khai báo, không phải mọi mong muốn đều là điều kiện bắt buộc.

- **Ràng buộc cứng (hard constraint):** kết quả vi phạm là không hợp lệ. Ví dụ, một nhân viên không được trực ở hai địa điểm cùng thời điểm.
- **Ràng buộc mềm hoặc mục tiêu (soft constraint/objective):** hệ thống cố gắng đáp ứng hoặc tối ưu, nhưng có thể đánh đổi khi không thể đạt tất cả. Ví dụ, ưu tiên phân công nhân viên gần nhà.

Nếu yêu cầu nói “không được thiếu người ở bất kỳ ca nào” và “cố gắng phân công công bằng”, điều thứ nhất thường là ràng buộc cứng, còn điều thứ hai là mục tiêu tối ưu. Phân biệt hai loại giúp engine biết điều gì tuyệt đối không được vi phạm và điều gì có thể đánh đổi.

Khi có nhiều mục tiêu, cần xác định thứ tự ưu tiên hoặc cách tính trọng số. “Giảm chi phí và giảm thời gian” chưa đủ để biết một phương án rẻ hơn nhưng chậm hơn có tốt hơn hay không. Ta có thể quy định ưu tiên chi phí trước, hoặc định nghĩa hàm mục tiêu kết hợp hai tiêu chí với đơn vị và trọng số rõ ràng.

## 3. Yêu cầu thiếu: khi đặc tả để lại khoảng trống

Yêu cầu thiếu không nhất thiết chứa câu sai. Vấn đề là có một trường hợp quan trọng mà đặc tả chưa quyết định, khiến nhiều cách triển khai khác nhau đều có vẻ hợp lý.

### Ví dụ: chính sách giảm giá thành viên

Giả sử yêu cầu ban đầu là:

> Thành viên được giảm 10% cho đơn hàng từ 500.000 đồng.

Một số quyết định còn bỏ ngỏ:

- “Thành viên” là thành viên đang hoạt động tại thời điểm đặt hàng hay tại thời điểm thanh toán?
- Giá trị đơn hàng được tính trước hay sau mã giảm giá khác?
- Đơn hàng đúng 500.000 đồng có đủ điều kiện không?
- Mức giảm có áp dụng cho phí giao hàng, thuế và sản phẩm đang khuyến mãi không?
- Khách hàng có thể dùng nhiều mã giảm giá không?
- Nếu trạng thái thành viên hoặc giá thay đổi giữa lúc đặt và thanh toán, hệ thống dùng thời điểm nào?

Hai nhóm triển khai có thể đưa ra kết quả khác nhau mà không nhóm nào vi phạm câu mô tả ban đầu. Đây là dấu hiệu đặc tả chưa đủ chính xác.

Ta có thể chuyển yêu cầu thành các quy tắc rõ hơn:

```text
Điều kiện đủ tư cách:
  customer.membership_status = ACTIVE tại thời điểm checkout

Điều kiện ngưỡng:
  merchandise_subtotal_after_item_discounts >= 500000 VND

Mức giảm:
  discount = 10% * merchandise_subtotal_after_item_discounts

Giới hạn:
  Không áp dụng lên phí giao hàng và thuế.
  Không cộng dồn với mã giảm giá cấp đơn hàng.
```

Đây mới là bản phác thảo; chủ sản phẩm vẫn cần xác nhận quy tắc thời điểm, cách làm tròn tiền và cách xử lý đơn bị hủy hoặc hoàn trả. Việc viết rõ các trường còn thiếu biến câu hỏi mơ hồ thành những quyết định có thể thảo luận và kiểm thử.

### Khoảng trống thường ẩn trong dữ liệu

SQL là ví dụ dễ thấy về việc dữ liệu thiếu ảnh hưởng đến ngữ nghĩa. `NULL` không đồng nghĩa với số 0, chuỗi rỗng hay giá trị `false`. Trong logic ba giá trị của SQL, một phép so sánh với `NULL` thường cho kết quả `UNKNOWN`, không phải `TRUE` hoặc `FALSE`.

```sql
SELECT order_id
FROM orders
WHERE payment_status = 'PAID';
```

Truy vấn chỉ trả về các dòng mà điều kiện `WHERE` là `TRUE`. Dòng có `payment_status IS NULL` không được trả về. Nếu đặc tả chưa nói dữ liệu thiếu có nghĩa là “chưa thanh toán”, “chưa biết” hay “dữ liệu lỗi”, lập trình viên không nên tự suy diễn rồi dùng `COALESCE` để gán mặc định tùy ý.

Tương tự, trong Java Stream:

```java
List<Order> eligible = orders.stream()
    .filter(order -> order.amount() >= threshold)
    .toList();
```

Nếu `amount()` trả về kiểu đối tượng có thể là `null`, biểu thức có thể phát sinh lỗi khi tự động mở hộp. Nếu dữ liệu thiếu được phép tồn tại, đặc tả cần nói rõ: loại đơn đó khỏi kết quả, đưa vào danh sách cần kiểm tra hay xem là dữ liệu không hợp lệ và từ chối toàn bộ yêu cầu.

Không nên gộp các trạng thái “không có dữ liệu”, “không biết dữ liệu” và “dữ liệu bằng 0” thành một trạng thái nếu nghiệp vụ phân biệt chúng.

### Thiếu quy tắc không đồng nghĩa với engine hoạt động sai

Nếu đặc tả cho phép hai kết quả, engine trả về một trong hai kết quả đó có thể vẫn đúng theo hợp đồng. Ví dụ, một truy vấn không có `ORDER BY` không cam kết thứ tự dòng kết quả. Nếu ứng dụng hiển thị dòng đầu tiên như “đơn hàng mới nhất” nhưng truy vấn không quy định thứ tự theo thời gian, lỗi nằm ở giả định của ứng dụng hoặc đặc tả, không phải ở bộ tối ưu hóa cơ sở dữ liệu.

Khi phát hiện khoảng trống, hãy ghi nhận trường hợp, các cách hiểu có thể có, tác động của từng cách hiểu và người có quyền quyết định. Chỉ bổ sung mặc định khi mặc định đó được thống nhất và có thể kiểm tra.

## 4. Yêu cầu mâu thuẫn: khi không thể thỏa tất cả điều kiện

Yêu cầu mâu thuẫn xuất hiện khi hai hoặc nhiều quy tắc bắt buộc không thể cùng đúng trong cùng phạm vi dữ liệu hoặc cùng thời điểm.

### Ví dụ mâu thuẫn trực tiếp

Giả sử một tác vụ phải bắt đầu sau 09:00 và đồng thời phải bắt đầu trước 08:30:

```text
start_time >= 09:00
start_time <  08:30
```

Không có giá trị `start_time` nào thỏa cả hai điều kiện. Bộ giải constraint có thể kết luận mô hình không khả thỏa (UNSAT). Thêm tài nguyên tính toán không làm hai bất đẳng thức này trở nên tương thích.

Một ví dụ khác là yêu cầu phân công một nhân viên duy nhất vào hai ca trùng thời gian, trong khi quy tắc cũng cấm một nhân viên làm hai ca đồng thời. Nếu cả hai ca đều bắt buộc được giao cho người đó, dữ liệu đầu vào và các ràng buộc không thể cùng thỏa mãn.

### Mâu thuẫn do cách diễn đạt hoặc phạm vi

Không phải mọi cặp câu có vẻ đối lập đều là mâu thuẫn logic. “Hệ thống phản hồi nhanh” và “hệ thống xử lý đầy đủ dữ liệu” có thể cùng đạt được nếu tài nguyên và kiến trúc cho phép; chúng chỉ là yêu cầu chưa định lượng. “Lưu dữ liệu trong 30 ngày” và “xóa dữ liệu sau 7 ngày” có thể mâu thuẫn nếu cùng áp dụng cho một loại dữ liệu và cùng một mốc tính, nhưng không mâu thuẫn nếu một quy tắc nói về log tạm còn quy tắc kia nói về hồ sơ giao dịch.

Trước khi kết luận có xung đột, hãy kiểm tra:

1. Hai yêu cầu có áp dụng cho cùng đối tượng không?
2. Chúng có hiệu lực trong cùng khoảng thời gian và cùng phạm vi môi trường không?
3. Một yêu cầu có phải mục tiêu mềm còn yêu cầu kia là ràng buộc cứng không?
4. Có quy tắc ưu tiên hoặc ngoại lệ đã được định nghĩa không?
5. Xung đột xuất phát từ dữ liệu đầu vào cụ thể hay từ chính bộ quy tắc?

### Hard constraint và soft constraint khi có xung đột

Nếu hai ràng buộc cứng xung đột, hệ thống không có quyền tự bỏ một ràng buộc để tạo kết quả trông có vẻ hợp lý. Cần báo không có lời giải, nêu các điều kiện liên quan và chuyển quyết định cho chủ sở hữu nghiệp vụ.

Nếu nhiều mục tiêu mềm xung đột, engine có thể tìm phương án đánh đổi theo chính sách đã công bố. Chẳng hạn, một bộ lập lịch có thể ưu tiên đủ người cho mọi ca trước, sau đó giảm số lần đổi ca và cuối cùng cân bằng số giờ làm. Thứ tự ưu tiên này phải là một phần của đặc tả, không nên để kết quả phụ thuộc vào chi tiết ngẫu nhiên của thuật toán tìm kiếm.

Với mục tiêu có trọng số, cần kiểm tra đơn vị và thang đo. Một trọng số quá lớn hoặc quá nhỏ có thể khiến một tiêu chí gần như bị bỏ qua. Với ưu tiên theo thứ bậc (lexicographic), engine tối ưu tiêu chí quan trọng nhất trước rồi mới xét tiêu chí kế tiếp.

### Chẩn đoán xung đột

Trong các hệ thống logic hoặc constraint, một kỹ thuật hữu ích là tìm **tập con không khả thỏa** (unsatisfiable core): một nhóm nhỏ các điều kiện đã đủ tạo ra mâu thuẫn. Nhóm phát triển có thể dùng tập này để giải thích vì sao không có lời giải và yêu cầu người phụ trách xem xét đúng các quy tắc liên quan.

Không phải engine nào cũng cung cấp unsatisfiable core. Khi không có công cụ đó, có thể phân nhóm ràng buộc, tắt từng nhóm trong môi trường kiểm thử hoặc thu hẹp dữ liệu để tìm điều kiện gây xung đột. Việc này chỉ nhằm chẩn đoán; không được âm thầm loại bỏ điều kiện khỏi đặc tả sản xuất.

Một bộ giải hết thời gian trước khi tìm thấy nghiệm cũng không đồng nghĩa với UNSAT. Cần phân biệt ít nhất ba trạng thái: tìm được nghiệm (SAT), chứng minh không có nghiệm (UNSAT), và chưa kết luận được trong giới hạn thời gian hoặc tài nguyên (UNKNOWN/TIMEOUT). Báo cáo trạng thái chính xác giúp người dùng không nhầm “chưa tìm thấy” với “không tồn tại”.

## 5. Ngữ nghĩa của từng công nghệ có thể làm lộ khoảng trống

Một đặc tả chỉ có ý nghĩa khi biết engine diễn giải nó theo quy tắc nào. Cùng một câu nghiệp vụ có thể được biểu diễn trong nhiều công nghệ, nhưng mỗi công nghệ có các quy ước riêng.

| Hình thức | Những điểm ngữ nghĩa cần làm rõ | Rủi ro khi bỏ sót |
|---|---|---|
| SQL | `NULL`, phép so sánh, phép nối, bản ghi trùng, transaction và thứ tự kết quả | Truy vấn bỏ sót dòng, đếm khác dự kiến hoặc trả kết quả theo thứ tự không được bảo đảm |
| Java Stream | Thứ tự encounter, xử lý `null`, thao tác ngắn mạch, song song và tác dụng phụ | Kết quả phụ thuộc thứ tự, lỗi runtime hoặc hành vi khác khi chạy song song |
| Logic/constraint | Miền biến, lượng từ, giả định thế giới đóng/mở, ràng buộc cứng/mềm và điều kiện dừng | Kết luận sai về dữ kiện không tồn tại, mô hình vô nghiệm hoặc chưa giải xong |
| DSL | Kiểu dữ liệu, độ ưu tiên toán tử, giá trị mặc định, phạm vi tên và phiên bản ngôn ngữ | Hai nơi hiểu cùng biểu thức theo cách khác nhau |
| Desired state | Nguồn sở hữu cấu hình, cách reconcile, trạng thái thực tế, retry và hội tụ | Các controller tranh chấp, trạng thái dao động hoặc cấu hình không thể đạt được |

### SQL: thứ tự và giá trị chưa biết

Quan hệ trong SQL không mặc nhiên có thứ tự hiển thị. Nếu yêu cầu cần “mới nhất trước”, truy vấn phải chỉ rõ cột sắp xếp và tiêu chí phụ để xử lý các thời điểm bằng nhau:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC;
```

Nếu không có `ORDER BY`, ứng dụng không nên dựa vào thứ tự tình cờ của một kế hoạch thực thi. Tương tự, điều kiện với `NULL` cần được viết rõ bằng `IS NULL` hoặc `IS NOT NULL` khi muốn kiểm tra trạng thái thiếu.

### Java Stream: thứ tự và tác dụng phụ

Stream có thể chạy tuần tự hoặc song song. Các thao tác có tác dụng phụ như cập nhật một biến dùng chung trong `forEach` có thể tạo race condition hoặc kết quả phụ thuộc thứ tự khi chạy song song. Nếu đặc tả yêu cầu thứ tự ổn định hoặc mỗi phần tử chỉ được ghi một lần, cần chọn thao tác và cấu trúc phù hợp, đồng thời tránh để tác dụng phụ ẩn trong `map` hay `filter`.

```java
List<String> names = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(Order::customerName)
    .sorted()
    .toList();
```

Pipeline này mô tả lọc rồi ánh xạ và sắp xếp tên. Nếu nghiệp vụ cần giữ thứ tự theo thời điểm tạo đơn, `sorted()` không tham số chưa đủ; cần chỉ rõ comparator theo `createdAt` và quy tắc xử lý giá trị thời gian bị thiếu.

### Logic và constraint: sự vắng mặt của dữ kiện

Trong một số hệ logic, dữ kiện không được khai báo có thể được xem là sai theo giả định thế giới đóng (closed-world assumption). Trong hệ khác, dữ kiện chưa biết vẫn được xem là chưa xác định theo giả định thế giới mở (open-world assumption). Cách hiểu này ảnh hưởng trực tiếp đến câu hỏi như “khách hàng có bị khóa không?” nếu hệ thống không tìm thấy bản ghi khóa.

Đặc tả cần nói rõ dữ liệu đến từ nguồn nào, nguồn có đầy đủ không và sự vắng mặt có mang ý nghĩa phủ định hay không. Không thể suy ra rằng “không tìm thấy bằng chứng” luôn đồng nghĩa với “đã chứng minh điều ngược lại”.

### DSL và desired state: mặc định và quyền sở hữu

DSL có thể cho phép giá trị mặc định, kế thừa cấu hình hoặc ghi đè theo môi trường. Nếu không định nghĩa thứ tự ưu tiên, hai nhóm có thể đọc cùng một file cấu hình nhưng hiểu khác giá trị cuối cùng.

Trong mô hình desired state, một controller liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn rồi thực hiện điều chỉnh. Nếu hai controller cùng quản lý một trường hoặc hai cấu hình cùng yêu cầu giá trị trái ngược, hệ thống có thể liên tục ghi đè qua lại. Cần xác định rõ ai sở hữu từng phần trạng thái, cách hợp nhất cấu hình và điều kiện được xem là đã hội tụ.

## 6. Quy trình biến yêu cầu thành đặc tả có thể kiểm tra

Một quy trình thực tế có thể đi theo các bước sau:

### Bước 1: Viết lại yêu cầu bằng câu có thể xác minh

Thay “hệ thống phải nhanh” bằng mục tiêu có thể đo, chẳng hạn “95% yêu cầu tìm kiếm hoàn tất trong 300 ms ở tải 500 yêu cầu/giây”. Thay “không phân công quá nhiều” bằng giới hạn số giờ hoặc số ca trong một khoảng thời gian. Định lượng các từ như nhanh, hợp lý, gần đây, thường xuyên và ưu tiên.

### Bước 2: Liệt kê điều kiện, miền dữ liệu và giả định

Ghi rõ thực thể, thuộc tính, kiểu dữ liệu, đơn vị, miền giá trị, nguồn dữ liệu và giả định về tính đầy đủ. Tách điều kiện bắt buộc khỏi mục tiêu tối ưu. Nếu có giá trị mặc định, ghi rõ ai phê duyệt và khi nào được áp dụng.

### Bước 3: Lập bảng quyết định cho các trường hợp biên

Ví dụ cho ngưỡng giảm giá:

| Trạng thái thành viên | Giá trị tính giảm | Kết quả |
|---|---:|---|
| ACTIVE | Nhỏ hơn 500.000 VND | Không giảm |
| ACTIVE | Bằng 500.000 VND | Giảm 10% theo cơ sở tính đã định nghĩa (điều kiện dùng `>=`) |
| ACTIVE | Lớn hơn 500.000 VND | Giảm 10% theo cơ sở tính đã định nghĩa |
| INACTIVE | Bất kỳ | Không giảm |
| NULL/không xác định | Bất kỳ | Từ chối hoặc đưa vào xử lý ngoại lệ theo chính sách đã chốt |

Bảng này buộc người viết quyết định hành vi cho các trường hợp dễ bị bỏ quên. Nếu một dòng chưa có kết quả, đó là khoảng trống cần xử lý trước khi triển khai.

### Bước 4: Kiểm tra tính nhất quán và khả thỏa

Rà soát các quy tắc có cùng phạm vi, đơn vị và thời điểm. Với mô hình constraint, chạy bộ kiểm tra khả thỏa trên các bộ dữ liệu đại diện. Với SQL hoặc DSL, kiểm tra xem các điều kiện có loại trừ toàn bộ dữ liệu hợp lệ hay tạo ra nhánh không thể đạt tới. Với desired state, xác định các controller có đang sở hữu cùng một trường hay không.

### Bước 5: Chuyển quy tắc thành kiểm thử

Mỗi quy tắc quan trọng cần có ít nhất một ví dụ đúng, một ví dụ sai và các ca biên. Bổ sung kiểm thử cho `NULL`, giá trị bằng ngưỡng, khoảng thời gian, dữ liệu trùng và trường hợp không có lời giải. Với quy tắc có thể mô tả bằng tính chất, có thể dùng property-based testing để sinh nhiều đầu vào và kiểm tra bất biến.

Ví dụ, nếu quy tắc nói tổng chiết khấu không thể âm, một tính chất kiểm thử là với mọi giỏ hàng hợp lệ, `discount >= 0`. Nếu quy tắc nói một nhân viên không được trùng lịch, mọi cặp ca được giao cho cùng nhân viên phải không giao nhau.

### Bước 6: Đo engine và kiểm tra tác dụng phụ

Sau khi kết quả đúng theo đặc tả, mới đánh giá cách engine thực thi: xem kế hoạch truy vấn SQL, chi phí pipeline Stream, thời gian giải constraint hoặc độ trễ hội tụ của controller. Kiểm tra transaction, retry, tính lặp an toàn và tác dụng phụ. Một kế hoạch nhanh không chứng minh đặc tả đúng; một bài kiểm thử qua không chứng minh yêu cầu đã đầy đủ.

## 7. Cách xử lý khi phát hiện vấn đề

| Phát hiện | Cách xử lý phù hợp | Điều cần tránh |
|---|---|---|
| Yêu cầu thiếu | Nêu trường hợp chưa được quy định, đưa ra các cách hiểu và yêu cầu người có thẩm quyền chốt | Tự chọn một mặc định nghiệp vụ rồi coi đó là yêu cầu |
| Yêu cầu mơ hồ | Viết lại bằng điều kiện, đơn vị, thời điểm và ví dụ cụ thể | Chỉ đổi từ ngữ nhưng vẫn giữ nhiều cách hiểu |
| Yêu cầu mâu thuẫn | Xác định phạm vi, tìm nhóm quy tắc xung đột, yêu cầu quyết định ưu tiên hoặc sửa điều kiện | Âm thầm bỏ qua một điều kiện cứng |
| Không có nghiệm với dữ liệu hiện tại | Báo rõ dữ liệu và ràng buộc khiến bài toán không khả thỏa; đề xuất đầu vào cần bổ sung nếu phù hợp | Nới lỏng quy tắc mà không được phê duyệt |
| Engine chưa kết luận | Báo trạng thái timeout/unknown và giới hạn đã gặp; cân nhắc tài nguyên hoặc mô hình | Gọi timeout là UNSAT hoặc khẳng định không có lời giải |
| Kết quả đúng nhưng chậm | Đo và tối ưu kế hoạch thực thi trong khi giữ nguyên ngữ nghĩa | Thay đổi điều kiện để đạt tốc độ mà không đánh giá tác động nghiệp vụ |

Khi thay đổi đặc tả, cần quản lý phiên bản và lưu lại lý do. Một thay đổi nhỏ như đổi `>` thành `>=` có thể ảnh hưởng đến hóa đơn, báo cáo và dữ liệu lịch sử. Các hệ thống quan trọng nên có ví dụ chuẩn hoặc bộ kiểm thử hồi quy để so sánh hành vi giữa các phiên bản.

## 8. Những hiểu lầm thường gặp

**“Đặc tả càng dài càng đầy đủ.”** Không hẳn. Văn bản dài nhưng không định nghĩa đơn vị, thời điểm hoặc trường hợp biên vẫn có thể thiếu. Độ đầy đủ được đánh giá bằng khả năng quyết định hành vi, không phải số trang.

**“Nếu engine chạy thành công thì yêu cầu đã đúng.”** Không đúng. Engine có thể thực thi hoàn hảo một đặc tả sai hoặc thiếu. Thành công kỹ thuật chỉ cho biết engine đã xử lý biểu thức theo ngữ nghĩa của nó.

**“Không có dữ liệu nghĩa là điều kiện sai.”** Không phải lúc nào cũng vậy. SQL có `NULL` và logic ba giá trị; một số hệ logic dùng giả định thế giới mở. Cần định nghĩa ý nghĩa của sự vắng mặt và dữ liệu chưa biết.

**“Mục tiêu mềm có thể thay thế ràng buộc cứng.”** Không đúng nếu chưa có chính sách ưu tiên. Một bộ tối ưu có thể đánh đổi các mục tiêu mềm, nhưng không được tự ý vi phạm điều kiện bắt buộc.

**“Không tìm thấy nghiệm nghĩa là chắc chắn vô nghiệm.”** Không đúng. Bộ giải có thể đã hết thời gian hoặc tài nguyên mà chưa kết luận. Cần phân biệt SAT, UNSAT và UNKNOWN/TIMEOUT.

**“Kiểm thử đầy đủ chứng minh đặc tả đầy đủ.”** Không đúng. Kiểm thử chỉ bao phủ những trường hợp đã được nghĩ tới và đưa vào bộ kiểm thử. Bảng quyết định, rà soát nghiệp vụ và phân tích giả định vẫn cần thiết để tìm những trường hợp bị bỏ sót.

## 9. Tự kiểm tra mức độ hiểu

1. Yêu cầu “thành viên được giảm 10% cho đơn hàng từ 500.000 đồng” còn thiếu những quyết định nào trước khi viết SQL hoặc DSL?
2. Vì sao một truy vấn SQL có thể trả về kết quả đúng theo ngữ nghĩa SQL nhưng vẫn sai với mong đợi của màn hình hiển thị “đơn mới nhất”?
3. Phân biệt đặc tả chưa đầy đủ với đặc tả mâu thuẫn bằng một ví dụ cho mỗi trường hợp.
4. Trong bài toán lập lịch, điều kiện “không trùng ca” và mục tiêu “giảm số lần đổi ca” nên được mô hình hóa khác nhau như thế nào?
5. Một bộ giải báo timeout. Cần thông tin nào để phân biệt timeout với kết luận không có nghiệm?
6. Vì sao phải xác định ý nghĩa của `NULL`, dữ kiện vắng mặt và giá trị mặc định trước khi triển khai quy tắc?

Hãy xem đặc tả như hợp đồng mà engine phải tuân theo. Trước khi tối ưu cách thực thi, cần bảo đảm hợp đồng mô tả đúng phạm vi, không bỏ ngỏ hành vi quan trọng và không yêu cầu những điều không thể đồng thời xảy ra.
