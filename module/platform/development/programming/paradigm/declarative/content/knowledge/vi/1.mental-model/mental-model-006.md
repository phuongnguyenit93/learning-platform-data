# Quan hệ giữa lập trình khai báo, lập trình hàm, logic và ràng buộc

## 1. Bốn khái niệm trả lời những câu hỏi khác nhau

Lập trình khai báo (declarative programming) tập trung mô tả **kết quả cần có, quy tắc phải thỏa mãn hoặc trạng thái mong muốn**. Người viết chương trình nêu điều gì đúng hoặc cần đạt được; bộ thực thi chịu trách nhiệm chọn cách tính toán phù hợp trong phạm vi ngữ nghĩa mà ngôn ngữ cho phép.

Lập trình hàm (functional programming), lập trình logic (logic programming) và lập trình ràng buộc (constraint programming) có liên hệ chặt chẽ với cách tiếp cận này, nhưng chúng không phải bốn tên gọi thay thế cho nhau. Chúng nhấn mạnh những khía cạnh khác nhau:

- **Khai báo** hỏi: *Ta muốn kết quả hoặc trạng thái nào?*
- **Hàm** hỏi: *Ta có thể biểu diễn phép biến đổi dữ liệu bằng những hàm nào, và kết hợp chúng ra sao?*
- **Logic** hỏi: *Những sự kiện và quy tắc nào cho phép suy ra một kết luận?*
- **Ràng buộc** hỏi: *Những điều kiện nào phải đồng thời đúng, và nghiệm nào thỏa mãn chúng?*

Các cách tiếp cận này có thể xuất hiện cùng nhau trong một hệ thống. Một truy vấn SQL là khai báo; biểu thức dùng để lọc và biến đổi dữ liệu trong truy vấn có thể mang phong cách hàm; một hệ thống luật có thể suy diễn các sự kiện; còn bộ giải ràng buộc có thể tìm cấu hình thỏa điều kiện do hệ thống luật tạo ra.

## 2. Khai báo là cách mô tả, không phải một thuật toán duy nhất

Trong chương trình mệnh lệnh (imperative), người viết thường mô tả chuỗi thao tác: khởi tạo biến, duyệt phần tử, kiểm tra điều kiện, cập nhật trạng thái và trả kết quả. Với cách viết khai báo, người viết nêu điều kiện hoặc phép biến đổi ở mức khái niệm cao hơn, rồi giao phần lớn chiến lược thực thi cho một engine.

Ví dụ, yêu cầu lấy tên những đơn hàng đã thanh toán có thể được viết bằng SQL:

```sql
SELECT customer_name
FROM orders
WHERE payment_status = 'PAID';
```

Đoạn truy vấn mô tả tập kết quả cần lấy. Nó không chỉ định phải đọc từng dòng bằng vòng lặp nào, dùng chỉ mục nào hay thực hiện phép lọc trước hay sau một thao tác nội bộ khác. Hệ quản trị cơ sở dữ liệu phân tích truy vấn, kiểm tra kiểu và quyền, xây dựng kế hoạch thực thi, rồi có thể chọn cách truy cập dữ liệu dựa trên thống kê và chỉ mục.

Cùng yêu cầu đó có thể được diễn đạt theo kiểu mệnh lệnh:

```java
List<String> names = new ArrayList<>();
for (Order order : orders) {
    if ("PAID".equals(order.paymentStatus())) {
        names.add(order.customerName());
    }
}
```

Vòng lặp nói rõ cách duyệt và cách tích lũy kết quả. SQL để engine quyết định nhiều chi tiết đó. Tuy nhiên, khai báo không có nghĩa là chương trình không có cách thực thi. Mọi kết quả vẫn cần được tính bằng thuật toán và tài nguyên cụ thể; điểm khác biệt là thuật toán ấy được chọn ở tầng nào và người viết kiểm soát bao nhiêu chi tiết.

Ranh giới cũng không tuyệt đối. SQL có biểu thức, hàm, phép nối và thứ tự sắp xếp. Một chương trình mệnh lệnh có thể gọi thư viện khai báo. Một DSL có thể cho phép một vài chỉ thị điều khiển. Vì vậy, nên xem khai báo và mệnh lệnh như hai đầu của một phổ về mức độ kiểm soát cách thực thi.

## 3. Lập trình hàm: khai báo phép biến đổi bằng cách kết hợp hàm

Lập trình hàm xem tính toán như sự áp dụng và kết hợp các hàm. Những đặc điểm thường gặp gồm hàm là giá trị hạng nhất, hàm bậc cao, dữ liệu bất biến, hàm thuần và hạn chế trạng thái có thể thay đổi. Không phải ngôn ngữ hàm nào cũng bắt buộc mọi đặc điểm này, và một ngôn ngữ đa mô hình như Java có thể hỗ trợ phong cách hàm bên cạnh phong cách mệnh lệnh.

Ví dụ Java Stream diễn đạt cùng yêu cầu lọc đơn hàng rồi lấy tên khách hàng:

```java
List<String> names = orders.stream()
    .filter(order -> "PAID".equals(order.paymentStatus()))
    .map(Order::customerName)
    .toList();
```

`filter` mô tả điều kiện giữ lại phần tử; `map` mô tả phép chuyển mỗi đơn hàng thành tên khách hàng; `toList` yêu cầu thu kết quả thành danh sách. Chuỗi thao tác cho biết **các phép biến đổi cần áp dụng**, trong khi Stream API quản lý cách duyệt dữ liệu theo hợp đồng của nó.

Phong cách này thường được xem là khai báo hơn vòng lặp tường minh vì người đọc tập trung vào điều kiện và phép biến đổi. Tuy vậy, lập trình hàm không đồng nghĩa hoàn toàn với lập trình khai báo:

- Một hàm có thể chứa vòng lặp, cập nhật biến hoặc gọi thao tác có tác dụng phụ. Việc đặt mã trong một hàm không tự động làm nó khai báo.
- Một số chương trình hàm vẫn mô tả thứ tự tính toán rất cụ thể, chẳng hạn chuỗi thao tác I/O hoặc một phép đệ quy có chiến lược rõ ràng.
- Các hàm thuần và dữ liệu bất biến giúp kết quả ít phụ thuộc trạng thái bên ngoài, nhờ đó dễ suy luận và tối ưu hơn; nhưng chúng không tự quyết định toàn bộ kế hoạch thực thi.

Quan hệ có thể hiểu như sau: **lập trình hàm cung cấp công cụ để xây dựng biểu thức và phép biến đổi có tính kết hợp; lập trình khai báo là cách sử dụng những biểu thức ấy để mô tả điều cần tính thay vì điều khiển từng bước**. Hai khái niệm thường giao nhau, nhưng không đồng nhất.

## 4. Lập trình logic: khai báo sự kiện và luật suy diễn

Lập trình logic biểu diễn tri thức bằng các sự kiện (facts) và luật (rules). Chương trình nêu những quan hệ đúng; engine logic tìm cách chứng minh một truy vấn từ các quan hệ đó.

Ví dụ dạng Prolog:

```prolog
parent(mai, an).
parent(an, binh).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
```

Hai dòng đầu khai báo sự kiện về quan hệ cha mẹ. Luật `grandparent` nói rằng X là ông/bà của Z nếu tồn tại Y sao cho X là cha/mẹ của Y và Y là cha/mẹ của Z. Truy vấn `grandparent(mai, binh)` yêu cầu engine tìm chứng cứ cho quan hệ đó.

Điểm khai báo nằm ở chỗ chương trình mô tả quan hệ và quy tắc suy ra quan hệ mới, thay vì tự viết một thủ tục duyệt cây gia đình cho từng câu hỏi. Engine có thể dùng hợp nhất (unification), tìm kiếm và quay lui (backtracking), hoặc các kỹ thuật đánh giá khác tùy ngôn ngữ và hệ thống.

Tuy nhiên, cách viết logic không bảo đảm mọi chi tiết vận hành đều biến mất. Trong Prolog truyền thống, thứ tự mục tiêu trong một luật và thứ tự các mệnh đề có thể ảnh hưởng đáng kể đến quá trình tìm kiếm, hiệu năng, thậm chí việc chương trình có kết thúc hay không. Các thao tác như cắt (cut) hoặc I/O còn làm thay đổi hành vi tìm kiếm hay tạo tác dụng phụ. Do đó, người viết vẫn cần hiểu chiến lược đánh giá của engine khi thiết kế chương trình thực tế.

Lập trình logic đặc biệt phù hợp khi bài toán tự nhiên được diễn đạt thành quan hệ, luật nghiệp vụ, suy luận trên đồ thị tri thức hoặc truy vấn dữ liệu dẫn xuất. Nó khác với phong cách hàm ở trọng tâm: thay vì chủ yếu kết hợp phép biến đổi giá trị, chương trình logic tập trung vào việc chứng minh quan hệ từ tập sự kiện và luật.

## 5. Lập trình ràng buộc: mô tả điều kiện để tìm nghiệm

Lập trình ràng buộc mô hình hóa bài toán bằng biến, miền giá trị và các điều kiện phải thỏa mãn. Người viết không cần chỉ định đầy đủ từng bước thử giá trị; bộ giải (solver) tìm nghiệm bằng các kỹ thuật như truyền ràng buộc (constraint propagation), phân nhánh và tìm kiếm.

Giả sử cần xếp lịch cho ba công việc A, B và C. Mỗi công việc có giờ bắt đầu là một số nguyên từ 0 đến 8. A kéo dài 2 giờ, B kéo dài 3 giờ, C kéo dài 1 giờ. A phải hoàn thành trước khi B bắt đầu; C không được trùng thời gian với A. Mô hình có thể được mô tả bằng các điều kiện:

```text
startA, startB, startC ∈ {0, 1, ..., 8}
startB >= startA + 2
startC + 1 <= startA OR startC >= startA + 2
```

Các biểu thức xác định miền và quan hệ hợp lệ. Solver chịu trách nhiệm tìm các giá trị thỏa mãn, hoặc kết luận không có nghiệm trong mô hình đã cho. Nếu cần tối ưu, ta có thể bổ sung hàm mục tiêu, chẳng hạn giảm thời điểm kết thúc muộn nhất hoặc giảm tổng thời gian chờ.

Đây là cách diễn đạt khác với thuật toán thử từng giờ rồi tự kiểm tra mọi điều kiện. Solver có thể suy luận từ các ràng buộc để loại sớm những giá trị không thể tạo thành nghiệm. Dù vậy, hiệu năng vẫn phụ thuộc cách mô hình hóa, miền giá trị, chiến lược tìm kiếm và chất lượng solver. Một mô hình thiếu ràng buộc có thể trả về nghiệm không hợp lệ theo ý định nghiệp vụ; một mô hình có ràng buộc mâu thuẫn có thể không có nghiệm.

Lập trình ràng buộc thường hữu ích cho lập lịch, phân công, định tuyến, phân bổ tài nguyên, cấu hình và các bài toán tổ hợp. Trọng tâm của nó là **đặc tả không gian nghiệm hợp lệ**, trong khi lập trình logic nhấn mạnh **suy diễn quan hệ và chứng minh truy vấn**. Một số hệ thống kết hợp cả hai bằng cách cho phép luật tạo ra ràng buộc hoặc solver hỗ trợ suy luận.

## 6. So sánh vai trò và cách engine thực thi

| Cách tiếp cận | Thành phần được mô tả | Câu hỏi điển hình | Cơ chế thực thi thường gặp |
| --- | --- | --- | --- |
| Khai báo | Kết quả, điều kiện hoặc trạng thái mong muốn | Cần điều gì đúng? | Engine phân tích đặc tả và chọn kế hoạch thực thi |
| Hàm | Hàm và phép biến đổi có thể kết hợp | Biến dữ liệu này thành dữ liệu kia thế nào? | Áp dụng, kết hợp hàm; có thể tối ưu biểu thức theo ngữ nghĩa |
| Logic | Sự kiện, quan hệ và luật | Có thể suy ra điều gì từ tri thức đã có? | Hợp nhất, tìm kiếm, quay lui hoặc đánh giá theo điểm cố định |
| Ràng buộc | Biến, miền giá trị và điều kiện hợp lệ | Những nghiệm nào thỏa tất cả điều kiện? | Truyền ràng buộc, phân nhánh và tìm kiếm nghiệm |

Bảng này mô tả trọng tâm phổ biến, không phải ranh giới loại trừ. Khai báo là phạm vi rộng về cách đặc tả; hàm, logic và ràng buộc là những mô hình tính toán có thể được dùng để xây dựng chương trình mang tính khai báo.

### Engine là phần nối đặc tả với kết quả

Một đặc tả khai báo chỉ hữu ích khi có cơ chế diễn giải nó. Engine thường thực hiện một số công việc sau, dù tên gọi và thứ tự cụ thể thay đổi theo nền tảng:

1. **Phân tích và kiểm tra:** đọc cú pháp, kiểm tra kiểu, tên, quyền hoặc tính hợp lệ của mô hình.
2. **Lập kế hoạch:** chuyển đặc tả thành một kế hoạch hoặc biểu diễn trung gian có thể thực thi.
3. **Tối ưu:** chọn thứ tự phép toán, chỉ mục, chiến lược tìm kiếm, cách song song hóa hoặc cách loại bỏ phép tính dư thừa khi ngữ nghĩa cho phép.
4. **Thực thi:** chạy kế hoạch, truy cập dữ liệu, suy diễn sự kiện hoặc tìm nghiệm.
5. **Trả kết quả và quan sát:** cung cấp kết quả, lỗi, thống kê hoặc dấu vết để người vận hành đánh giá.

Ví dụ, cơ sở dữ liệu có thể đổi thứ tự phép nối hoặc chọn chỉ mục khác mà vẫn giữ nguyên ý nghĩa truy vấn. Stream engine có thể trì hoãn các thao tác trung gian cho đến khi có thao tác kết thúc. Engine logic có thể chọn thứ tự đánh giá mục tiêu. Solver có thể chọn biến tiếp theo để phân nhánh. Các lựa chọn này thuộc chiến lược thực thi; chúng cần bảo toàn ngữ nghĩa mà chương trình đã cam kết.

Không phải mọi tối ưu đều luôn hợp lệ. Engine chỉ được thay đổi kế hoạch khi kết quả quan sát được vẫn phù hợp với hợp đồng ngôn ngữ. Nếu biểu thức có tác dụng phụ hoặc phụ thuộc thứ tự, không gian tối ưu có thể bị thu hẹp vì đổi thứ tự có thể làm thay đổi hành vi.

## 7. DSL và cấu hình trạng thái mong muốn

Ngôn ngữ chuyên biệt cho miền (domain-specific language, DSL) cung cấp cú pháp phù hợp với một nhóm bài toán. Một truy vấn SQL, quy tắc định tuyến, biểu thức build và tệp cấu hình đều có thể đóng vai trò DSL. DSL có thể mang phong cách khai báo khi nó cho phép người dùng mô tả chính sách, quan hệ hoặc trạng thái đích bằng một ngôn ngữ nhỏ hơn ngôn ngữ lập trình tổng quát.

Trong hệ thống quản lý hạ tầng, cấu hình trạng thái mong muốn có thể nói rằng một dịch vụ cần có ba bản sao đang hoạt động. Bộ điều khiển (controller) quan sát trạng thái thực tế, so sánh với trạng thái mong muốn, rồi thực hiện các hành động cần thiết để đưa hệ thống về gần trạng thái đích. Chu trình này thường được gọi là reconciliation (đối soát và hội tụ trạng thái).

```yaml
service:
  name: checkout
  replicas: 3
```

Đoạn cấu hình nêu trạng thái cần đạt. Một thành phần khác phải diễn giải cấu hình và tạo ra hành động như khởi tạo, thay thế hoặc điều chỉnh tài nguyên. Vì vậy, lớp khai báo và lớp thực thi có trách nhiệm khác nhau: người khai báo nêu đích; controller quyết định và thực hiện các bước để hội tụ.

Muốn cách tiếp cận này đáng tin cậy, cần quan tâm đến tính lặp an toàn (idempotency), khả năng hội tụ, xử lý trạng thái lệch (drift), lỗi một phần và hành động lặp lại. Ví dụ, nếu controller khởi động lại giữa chừng, lần chạy sau cần tiếp tục từ trạng thái quan sát được mà không tạo ra tài nguyên trùng lặp. Một tệp cấu hình tự nó không bảo đảm hệ thống đạt trạng thái mong muốn; điều đó phụ thuộc vào controller, quyền truy cập, tài nguyên bên dưới và cách xử lý lỗi.

## 8. Khi các cách tiếp cận kết hợp trong một hệ thống

Hãy xét một dịch vụ phân công đơn hàng cho nhân viên giao hàng:

- SQL truy vấn các đơn hàng đang chờ và thông tin nhân viên.
- Các hàm thuần chuẩn hóa dữ liệu, tính điểm khoảng cách hoặc lọc nhân viên đủ điều kiện.
- Luật logic biểu diễn các quy tắc như nhân viên phải thuộc khu vực phục vụ của đơn hàng.
- Solver ràng buộc phân công nhân viên sao cho mỗi người không vượt quá tải cho phép và tổng chi phí được tối thiểu hóa.
- Một controller hoặc workflow thực hiện việc ghi nhận phân công và đồng bộ trạng thái với các hệ thống liên quan.

Mỗi mô hình giải quyết một phần tự nhiên của bài toán. Không cần ép toàn bộ hệ thống vào một phong cách duy nhất. Điều quan trọng là xác định ranh giới giữa đặc tả, tính toán và tác dụng phụ, đồng thời giữ cho hợp đồng dữ liệu giữa các phần rõ ràng.

## 9. Kiểm thử, hiệu năng và tác dụng phụ

Tính khai báo không làm mất nhu cầu kiểm thử. Nó thay đổi trọng tâm kiểm thử từ từng bước nội bộ sang ngữ nghĩa của đặc tả và hành vi của engine.

- **Kiểm tra kết quả:** xác nhận truy vấn trả đúng tập dữ liệu, luật suy ra đúng quan hệ hoặc solver chỉ trả nghiệm thỏa mọi điều kiện.
- **Kiểm tra biên:** thử dữ liệu rỗng, giá trị trùng, dữ liệu thiếu, miền nghiệm rỗng và trường hợp nhiều nghiệm.
- **Kiểm tra thuộc tính:** diễn đạt các bất biến cần giữ, chẳng hạn mọi phân công đều tuân thủ giới hạn tải; thử nhiều dữ liệu đầu vào để tìm vi phạm.
- **Kiểm tra kế hoạch và hiệu năng:** xem kế hoạch truy vấn, số lần đánh giá, kích thước không gian tìm kiếm, bộ nhớ và độ trễ. Kết quả đúng vẫn có thể quá chậm hoặc quá tốn tài nguyên.
- **Kiểm tra tác dụng phụ:** xác định thao tác nào ghi dữ liệu, gọi mạng, gửi thông báo hoặc thay đổi tài nguyên; thử lỗi giữa chừng và chạy lặp để xác nhận hệ thống phục hồi an toàn.

Đặc biệt, cần thận trọng với tác dụng phụ ẩn trong hàm, hàm do người dùng định nghĩa, luật hoặc callback. Một biểu thức trông như phép tính thuần có thể đọc đồng hồ, gọi dịch vụ bên ngoài hoặc ghi log. Khi engine thay đổi thứ tự, trì hoãn hay thực hiện song song, các phụ thuộc không được khai báo có thể tạo ra kết quả khó đoán. Thiết kế tốt làm rõ phần tính toán thuần, phần đọc trạng thái và phần tạo tác dụng phụ; đồng thời chỉ dựa vào những bảo đảm thứ tự mà nền tảng thực sự cung cấp.

## 10. Cách chọn mô hình phù hợp

Khi thiết kế một phần mềm, có thể dùng các câu hỏi sau để chọn cách diễn đạt:

1. Nếu bài toán chủ yếu hỏi dữ liệu nào cần lấy hoặc trạng thái nào cần đạt, hãy xem xét SQL, DSL khai báo hoặc cấu hình desired state.
2. Nếu bài toán chủ yếu biến đổi tập dữ liệu qua nhiều bước có thể kết hợp, hãy xem xét phong cách hàm với hàm thuần và dữ liệu bất biến.
3. Nếu bài toán tự nhiên được mô tả bằng sự kiện, quan hệ và quy tắc suy ra, hãy xem xét lập trình logic hoặc rule engine.
4. Nếu bài toán cần tìm một cấu hình thỏa nhiều điều kiện đồng thời, hãy xem xét mô hình ràng buộc và solver.
5. Nếu cần thay đổi hệ thống bên ngoài, hãy xác định rõ thành phần chịu trách nhiệm thực thi, xử lý lỗi, thử lại và bảo đảm tính lặp an toàn.

Không có lựa chọn nào luôn tốt nhất. Cần cân nhắc độ tự nhiên của mô hình, khả năng đọc hiểu, năng lực engine, chi phí vận hành, khả năng quan sát, độ dễ kiểm thử và mức độ kiểm soát cần thiết. Một mô hình khai báo tốt giúp người đọc hiểu điều kiện đúng của bài toán; một engine tốt biến đặc tả ấy thành kết quả hiệu quả; và một thiết kế tốt làm rõ những tác dụng phụ nằm ở đâu.

## Kết luận

Lập trình khai báo là cách mô tả kết quả, quy tắc hoặc trạng thái mong muốn ở mức trừu tượng phù hợp. Lập trình hàm cung cấp cách kết hợp các phép biến đổi; lập trình logic mô tả sự kiện và luật suy diễn; lập trình ràng buộc mô tả miền nghiệm và điều kiện hợp lệ. Chúng thường giao nhau và có thể phối hợp trong cùng một ứng dụng.

Để sử dụng hiệu quả, người phát triển cần hiểu cả hai phía: đặc tả nói điều gì, còn engine thực thi và tối ưu nó ra sao. Cần kiểm thử ngữ nghĩa, đánh giá hiệu năng và làm rõ tác dụng phụ để bảo đảm kết quả vẫn đúng khi dữ liệu, kế hoạch thực thi hoặc trạng thái hệ thống thay đổi.
