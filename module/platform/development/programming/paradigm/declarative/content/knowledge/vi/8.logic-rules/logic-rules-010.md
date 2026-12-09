# Phân biệt suy diễn quan hệ với hành động gây tác dụng phụ

Trong lập trình logic, một tập sự kiện và quy tắc mô tả những quan hệ nào đúng. Bộ suy diễn dùng các sự kiện và quy tắc đó để tìm ra những quan hệ có thể kết luận. Kết quả thường là một tập câu trả lời hoặc các sự kiện được suy ra. Việc suy diễn trả lời câu hỏi **điều gì đúng theo mô hình đã khai báo**.

Một hành động có tác dụng phụ làm thay đổi trạng thái hoặc tương tác với môi trường bên ngoài: ghi cơ sở dữ liệu, gửi thông điệp, gọi API, tạo tài nguyên, phát email hoặc ghi file. Hành động trả lời câu hỏi **hệ thống sẽ làm gì sau khi có kết luận**.

Hai phần này thường xuất hiện cạnh nhau trong ứng dụng dùng quy tắc, nhưng chúng có ngữ nghĩa và yêu cầu vận hành khác nhau. Bộ suy diễn có thể tìm lại kết quả, thử nhiều nhánh, đánh giá quy tắc theo thứ tự khác hoặc chạy song song. Một hành động bên ngoài có thể không an toàn nếu bị lặp, bị đảo thứ tự hoặc chỉ thực hiện một nửa. Vì vậy, thiết kế tốt cần xác định rõ ranh giới giữa việc suy ra một sự thật và việc thực hiện một thay đổi.

## 1. Suy diễn quan hệ là gì?

Một chương trình logic mô tả tri thức bằng **sự kiện** (facts) và **quy tắc** (rules). Sự kiện nêu những quan hệ đã biết; quy tắc mô tả khi nào có thể suy ra một quan hệ mới từ những quan hệ khác.

Ví dụ, một hệ thống tổ chức có thể lưu quan hệ cha mẹ:

~~~prolog
parent(An, Binh).
parent(Binh, Chi).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

Hai sự kiện đầu tiên khai báo các quan hệ parent. Quy tắc grandparent nói rằng X là ông/bà của Z khi tồn tại Y sao cho X là cha/mẹ của Y và Y là cha/mẹ của Z.

Truy vấn:

~~~prolog
?- grandparent(An, Who).
~~~

có thể suy ra:

~~~text
Who = Chi
~~~

Quy tắc không ra lệnh “đọc dòng thứ nhất, gán biến Y, rồi đọc dòng thứ hai”. Nó mô tả điều kiện để quan hệ grandparent đúng. Bộ suy diễn chọn cách tìm lời giải theo cơ chế của ngôn ngữ và engine.

### 1.1. Sự kiện, quy tắc và truy vấn có vai trò riêng

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Sự kiện | Tri thức đầu vào được xem là đúng trong mô hình | parent(An, Binh) |
| Quy tắc | Quan hệ có thể suy ra từ các điều kiện khác | grandparent(X, Z) nếu có hai quan hệ parent nối tiếp |
| Truy vấn | Câu hỏi cần tìm lời giải | grandparent(An, Who)? |
| Kết quả suy diễn | Các câu trả lời hoặc quan hệ được chứng minh | grandparent(An, Chi) |

Kết quả suy diễn là tri thức trong mô hình. Nó không tự động đồng nghĩa với việc phải gửi thông báo, tạo bản ghi hoặc gọi một dịch vụ. Một câu trả lời như “đơn hàng đủ điều kiện hoàn tiền” là một kết luận; việc chuyển tiền là một hành động riêng.

### 1.2. Datalog: quan hệ được định nghĩa bằng các quan hệ khác

Datalog thể hiện rõ cách tư duy quan hệ. Giả sử có các quan hệ:

~~~text
employee(alice).
employee(bob).
manager(alice, bob).

reports_to(X, Y) :- manager(Y, X).
coworker(X, Y) :-
    reports_to(X, M),
    reports_to(Y, M),
    X != Y.
~~~

Các quy tắc mô tả quan hệ reports_to và coworker. Truy vấn coworker(X, Y) yêu cầu engine tìm các cặp thỏa điều kiện. Tùy engine, kết quả có thể được tính bằng suy diễn từ dữ liệu đầu vào đến điểm cố định (bottom-up/fixpoint), hoặc bằng chiến lược truy vấn từ mục tiêu (top-down).

Một chương trình Datalog thuần tập trung vào quan hệ và các kết luận. Engine có thể lưu kết quả trung gian, tính lại hoặc tối ưu thứ tự đánh giá mà vẫn giữ nguyên tập câu trả lời theo ngữ nghĩa chương trình.

### 1.3. Suy diễn có thể tạo nhiều lời giải

Một truy vấn logic có thể có không, một hoặc nhiều lời giải. Ví dụ, một nhân viên có thể báo cáo cho nhiều quản lý trong mô hình dữ liệu, hoặc có nhiều đường đi dẫn đến cùng một quan hệ.

Vì thế, câu hỏi “lời giải đầu tiên là gì?” khác với câu hỏi “tập tất cả lời giải là gì?”. Nếu thứ tự hoặc lựa chọn một lời giải cụ thể có ý nghĩa nghiệp vụ, cần khai báo tiêu chí ưu tiên hoặc sắp xếp rõ ràng. Không nên dựa vào thứ tự tình cờ mà engine tìm thấy lời giải.

## 2. Hành động gây tác dụng phụ là gì?

Tác dụng phụ xảy ra khi việc đánh giá một biểu thức hoặc thực thi một quy tắc làm thay đổi thứ gì đó có thể quan sát bên ngoài kết quả logic.

Một số ví dụ:

- Ghi hoặc cập nhật hàng trong cơ sở dữ liệu.
- Gửi email, SMS hoặc thông báo.
- Gọi API của cổng thanh toán hoặc hệ thống đối tác.
- Phát message lên queue hoặc event bus.
- Tạo, sửa hoặc xóa file và tài nguyên hạ tầng.
- Cập nhật biến toàn cục, collection dùng chung hoặc trạng thái động của chương trình.
- Ghi audit log hoặc tăng bộ đếm vận hành.

Ví dụ, kết luận rằng một khách hàng đủ điều kiện nhận ưu đãi có thể được suy ra từ các quan hệ:

~~~prolog
eligible(Customer) :-
    customer(Customer),
    active_membership(Customer),
    total_spend(Customer, Amount),
    Amount >= 10000000.
~~~

Quy tắc trên mô tả quan hệ eligible. Nếu thay nó bằng một quy tắc vừa suy ra eligibility vừa gọi dịch vụ gửi coupon, chương trình đã trộn hai trách nhiệm. Khi engine tìm lại lời giải, gửi lại cùng sự kiện hoặc thử nhánh khác, coupon có thể bị gửi nhiều lần.

### 2.1. Kết luận không phải là mệnh lệnh

Giả sử truy vấn trả lời:

~~~text
eligible(alice)
eligible(binh)
~~~

Kết quả cho biết Alice và Binh thỏa điều kiện. Nó chưa xác định:

- Có phải gửi coupon ngay không?
- Gửi loại coupon nào?
- Nếu khách đã nhận coupon thì xử lý ra sao?
- Nếu dịch vụ gửi thông báo lỗi thì thử lại khi nào?
- Nếu hai tiến trình cùng xử lý Alice thì làm sao tránh gửi trùng?
- Ai có quyền phê duyệt hành động?

Đây là các quyết định điều phối và chính sách tác dụng phụ. Chúng cần một hợp đồng riêng.

### 2.2. Một hành động có thể thất bại giữa chừng

Một truy vấn logic có thể kết thúc bằng tập lời giải rỗng hoặc tập lời giải hợp lệ. Hành động bên ngoài có thêm nhiều trạng thái: đã bắt đầu, đã gửi yêu cầu, đã được hệ thống nhận, đã hoàn tất hoặc chưa rõ kết quả do timeout.

Ví dụ, client gọi API thanh toán nhưng bị timeout. Client không biết phía đối tác đã trừ tiền hay chưa. Nếu gửi lại một yêu cầu không có khóa idempotency, khách hàng có thể bị trừ tiền hai lần. Đây không phải vấn đề tìm lời giải; đây là vấn đề giao dịch phân tán và thực thi hành động.

## 3. Vì sao không nên trộn suy diễn với tác dụng phụ?

Suy diễn quan hệ thường được thiết kế để engine có thể đánh giá theo chiến lược linh hoạt. Tác dụng phụ lại cần kiểm soát số lần, thứ tự, tính nguyên tử và khả năng phục hồi.

### 3.1. Backtracking có thể đánh giá lại một biểu thức

Trong Prolog, engine có thể quay lui (backtracking) để tìm lời giải tiếp theo. Nếu một predicate có hành động ghi log hoặc gửi thông điệp, hành động đó có thể xảy ra trên nhiều nhánh tìm kiếm.

Ví dụ:

~~~prolog
candidate(alice).
candidate(binh).

notify_if_eligible(Person) :-
    candidate(Person),
    write(Person),
    nl.
~~~

Truy vấn notify_if_eligible(Person) có thể in nhiều ứng viên khi người dùng yêu cầu các lời giải tiếp theo. Lệnh write là tác dụng phụ; nó không phải một phần của quan hệ candidate. Nếu một nhánh thất bại sau khi đã in, phần ghi ra màn hình không được “hoàn tác” khi engine quay lui.

Một truy vấn logic thuần có thể được đánh giá lại mà không làm thay đổi thế giới bên ngoài. Khi đưa I/O hoặc cập nhật trạng thái vào predicate, hành vi quan sát phụ thuộc vào cách tìm kiếm và backtracking.

### 3.2. Engine có thể đánh giá lại hoặc thay đổi thứ tự

Một bộ suy diễn có thể:

- Tính lại quan hệ khi dữ liệu đầu vào thay đổi.
- Lưu kết quả trung gian rồi tái sử dụng.
- Đổi thứ tự đánh giá các điều kiện tương đương.
- Chạy các nhánh độc lập song song.
- Dừng sớm khi đã tìm đủ câu trả lời.
- Thử lại một quy tắc hoặc một lần xử lý sau lỗi.

Những lựa chọn đó thường hợp lệ đối với phần suy diễn nếu ngữ nghĩa quan hệ vẫn được giữ. Nhưng chúng có thể làm thay đổi số lần gọi API, thứ tự gửi email hoặc số bản ghi được ghi nếu hành động bị nhúng trong quá trình đánh giá.

### 3.3. Tác dụng phụ làm mất tính thuần và khả năng tái lập

Một quan hệ thuần được xác định bởi dữ liệu và quy tắc. Cùng một đầu vào logic trong cùng ngữ cảnh sẽ cho cùng tập kết luận.

Nếu predicate đọc thời gian hiện tại, gọi API, sinh số ngẫu nhiên hoặc sửa trạng thái toàn cục, kết quả có thể phụ thuộc môi trường và thời điểm đánh giá. Việc chạy lại cùng truy vấn có thể cho kết quả khác hoặc tạo thêm hành động.

Điều này làm khó:

- Kiểm thử kết quả bằng tập dữ liệu cố định.
- Giải thích tại sao một quan hệ được suy ra.
- Cache hoặc tái sử dụng kết quả.
- Chạy song song.
- So sánh kết quả trước và sau khi thay đổi quy tắc.
- Khôi phục sau lỗi giữa chừng.

## 4. Prolog: predicate quan hệ và các predicate không thuần

Prolog cho phép viết các quan hệ logic, nhưng cũng cung cấp các predicate có tác dụng phụ hoặc điều khiển quá trình tìm kiếm. Người viết cần nhận ra sự khác biệt.

### 4.1. Predicate quan hệ thuần

Ví dụ về quan hệ tổ tiên:

~~~prolog
parent(An, Binh).
parent(Binh, Chi).
parent(Chi, Dung).

ancestor(X, Y) :-
    parent(X, Y).

ancestor(X, Y) :-
    parent(X, Z),
    ancestor(Z, Y).
~~~

Truy vấn ancestor(An, Who) tìm các hậu duệ của An. Predicate mô tả quan hệ và có thể được dùng trong nhiều truy vấn khác nhau.

### 4.2. I/O là hành động

~~~prolog
print_ancestor(Person) :-
    ancestor(An, Person),
    write(Person),
    nl.
~~~

write và nl ghi ra thiết bị xuất. Chúng tạo tác dụng phụ có thể nhìn thấy ngay cả khi một nhánh tìm kiếm sau đó thất bại. Nếu tiếp tục yêu cầu lời giải tiếp theo, output có thể xuất hiện thêm.

Nếu mục tiêu chỉ là hiển thị kết quả, cách đơn giản hơn là để truy vấn trả lời rồi để tầng giao diện hoặc ứng dụng định dạng và hiển thị câu trả lời. Khi đó, phần logic vẫn có thể kiểm thử độc lập.

### 4.3. assert và retract thay đổi cơ sở dữ liệu động của chương trình

Prolog có các predicate như assertz/1 và retract/1 để thêm hoặc xóa clause trong cơ sở dữ liệu động. Ví dụ:

~~~prolog
remember_seen(Person) :-
    assertz(seen(Person)).
~~~

Mỗi lần gọi có thể thêm một fact vào trạng thái chương trình. Truy vấn sau đó sẽ quan sát dữ liệu mới. Đây là cập nhật trạng thái, không còn là suy diễn thuần từ một tập sự kiện cố định.

Cơ chế này có thể hữu ích cho một số ứng dụng, nhưng cần xác định vòng đời dữ liệu, đồng bộ, trùng lặp và khả năng khôi phục. Nếu chỉ cần tìm những người đã thấy trong một lần truy vấn, có thể dùng cấu trúc dữ liệu cục bộ hoặc phép thu thập kết quả thay vì sửa cơ sở dữ liệu logic toàn cục.

### 4.4. once và cut không biến tác dụng phụ thành an toàn

once(Goal) giới hạn việc lấy lời giải đầu tiên của Goal. Cut (!) có thể cắt bỏ các nhánh backtracking còn lại. Chúng ảnh hưởng chiến lược tìm kiếm và số lời giải được xét, nhưng không cung cấp giao dịch cho I/O hoặc cập nhật bên ngoài.

Dùng once để giảm số lần gọi predicate có tác dụng phụ có thể che triệu chứng, nhưng không bảo đảm hành động chỉ xảy ra một lần trong toàn hệ thống. Một request khác, tiến trình khác hoặc lần chạy lại sau timeout vẫn có thể thực hiện hành động lần nữa. Cần chính sách idempotency và điều phối riêng.

## 5. Datalog và mô hình điểm cố định

Datalog thường được dùng để suy ra các quan hệ từ dữ liệu. Với các quy tắc đệ quy, engine có thể lặp việc áp dụng quy tắc cho đến khi không tìm thấy sự kiện mới. Trạng thái ổn định đó được gọi là điểm cố định (fixpoint).

Ví dụ, quan hệ reachability trên đồ thị:

~~~text
edge(a, b).
edge(b, c).
edge(c, d).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :-
    reachable(X, Y),
    edge(Y, Z).
~~~

Từ các cạnh đầu vào, engine suy ra các cặp reachable. Khi không còn cặp mới, quá trình đạt điểm cố định.

Nếu một hành động gửi thông điệp được đặt trong quy tắc đệ quy, mỗi vòng lặp có thể kích hoạt nó. Engine có thể cần đánh giá lại các quan hệ khi thêm dữ liệu mới, hoặc khi tính lại toàn bộ chương trình. Việc phát message trong lúc tìm điểm cố định sẽ khiến một lần tính quan hệ có thể phát ra nhiều message hơn dự kiến.

Một mô hình rõ ràng giữ các quan hệ suy diễn trong phạm vi tính toán. Sau khi kết quả cuối được xác định, một thành phần khác so sánh kết quả với trạng thái đã xử lý và quyết định hành động cần thực hiện.

### 5.1. Đơn điệu và phủ định

Trong các chương trình Datalog đơn điệu, thêm sự kiện đầu vào thường chỉ có thể bổ sung kết luận, không làm mất các kết luận đã có. Điều này hỗ trợ tính toán gia tăng: engine có thể cập nhật kết quả khi có dữ liệu mới.

Phủ định làm ngữ nghĩa phức tạp hơn. Ví dụ, kết luận một khách hàng không có hóa đơn quá hạn phụ thuộc vào việc tập hóa đơn được xem là đầy đủ trong phạm vi nào. Datalog thường dùng phủ định phân tầng (stratified negation) hoặc các quy tắc ngữ nghĩa cụ thể để tránh vòng phụ thuộc phủ định không hợp lệ.

Nếu kết luận “không có vi phạm” được dùng để thực hiện một hành động quan trọng, cần biết dữ liệu đầu vào đã đầy đủ chưa. Sự vắng mặt của một fact trong nguồn dữ liệu chưa chắc chứng minh sự kiện đó không tồn tại trong thế giới thực.

## 6. Rule engine: điều kiện kích hoạt và phần consequence

Một số rule engine tách phần điều kiện (when) và phần consequence (then). Khi các fact thỏa điều kiện, engine tạo activation và có thể đưa nó vào agenda để chờ thực thi.

Ví dụ minh họa theo phong cách rule engine:

~~~text
rule "Flag high risk order"
when
    Order(status = "PENDING", amount > 10000000)
then
    insert(new RiskReviewRequired(order.id));
end
~~~

Phần when xác định điều kiện để kích hoạt quy tắc. Phần then thực hiện consequence, ở đây thêm một fact yêu cầu xem xét rủi ro vào working memory. Tùy engine, consequence có thể cập nhật fact, phát event hoặc gọi dịch vụ bên ngoài.

Đây là một điểm khác với mô hình quan hệ thuần: rule engine có thể gắn hành động với lần kích hoạt quy tắc. Người viết phải hiểu chính sách agenda và vòng đời activation của engine.

### 6.1. Agenda và thứ tự kích hoạt

Khi nhiều quy tắc cùng thỏa điều kiện, engine có thể có nhiều activation đang chờ. Cơ chế agenda quyết định activation nào được chạy trước. Một số engine hỗ trợ độ ưu tiên (salience), nhóm kích hoạt, chiến lược xung đột hoặc cơ chế kiểm soát vòng lặp.

Nếu consequence gây tác dụng phụ bên ngoài, thứ tự activation có thể ảnh hưởng đến kết quả. Ví dụ, một quy tắc gửi thông báo trước khi quy tắc khác cập nhật trạng thái đơn hàng có thể khiến thông báo phản ánh trạng thái cũ.

Không nên dựa vào thứ tự kích hoạt mặc định nếu thứ tự là yêu cầu nghiệp vụ. Hãy biểu diễn phụ thuộc hoặc điều phối rõ ràng, và kiểm thử với nhiều quy tắc cùng khớp.

### 6.2. Một fact được cập nhật có thể kích hoạt lại quy tắc

Consequence có thể insert, update hoặc delete fact trong working memory. Việc đó làm điều kiện của quy tắc khác thay đổi và có thể tạo activation mới. Nếu một quy tắc cập nhật fact theo cách khiến chính điều kiện của nó tiếp tục đúng, quy tắc có thể bị kích hoạt lặp hoặc tạo vòng lặp.

Cần xác định:

- Fact nào là đầu vào, fact nào là kết quả suy diễn?
- Khi nào một activation được xem là đã xử lý?
- Cập nhật nào làm quy tắc được kích hoạt lại?
- Có cần đánh dấu trạng thái xử lý hoặc nhóm activation không?
- Conquence có thể được thực hiện lại sau khi khôi phục phiên làm việc không?

Đối với hành động bên ngoài, không thể chỉ dựa vào working memory để bảo đảm exactly-once. Cần khóa idempotency, bản ghi trạng thái xử lý hoặc cơ chế giao tiếp tin cậy.

## 7. SQL: SELECT quan hệ và DML thay đổi dữ liệu

SQL cũng cho thấy ranh giới giữa truy vấn quan hệ và hành động.

Một câu SELECT thông thường mô tả tập hàng cần đọc:

~~~sql
SELECT order_id, customer_id, amount
FROM orders
WHERE status = 'PENDING'
  AND amount >= 10000000;
~~~

Nó trả về các đơn thỏa điều kiện. Ứng dụng có thể dùng tập kết quả để quyết định đơn nào cần kiểm tra thêm.

Các lệnh INSERT, UPDATE và DELETE thay đổi dữ liệu:

~~~sql
UPDATE orders
SET status = 'REVIEW_REQUIRED'
WHERE status = 'PENDING'
  AND amount >= 10000000;
~~~

Lệnh UPDATE thực hiện một hành động ghi. Nó có thể vi phạm ràng buộc, bị transaction rollback hoặc tranh chấp với thao tác khác. Cần xác định transaction boundary và cách xử lý lỗi.

Cũng cần nhớ SELECT không phải lúc nào cũng hoàn toàn không có tác dụng phụ: một số hệ quản trị cho phép gọi hàm do người dùng định nghĩa, hàm đọc sequence hoặc hàm có trạng thái trong biểu thức truy vấn. Không nên dựa vào thứ tự đánh giá hoặc số lần gọi những hàm như vậy nếu DBMS không bảo đảm. Truy vấn khai báo có thể được tối ưu và sắp xếp lại trong giới hạn ngữ nghĩa SQL.

Một cách thiết kế rõ là để SELECT xác định tập ứng viên, kiểm tra điều kiện nghiệp vụ, rồi thực hiện DML hoặc gọi dịch vụ trong một bước điều phối có kiểm soát.

## 8. Tách suy diễn và hành động thành hai giai đoạn

Một kiến trúc thường dễ hiểu hơn khi chia quá trình thành:

1. Nhận và xác thực dữ liệu đầu vào.
2. Suy diễn các quan hệ hoặc quyết định từ facts và rules.
3. Kiểm tra kết quả theo chính sách nghiệp vụ và quyền hạn.
4. Tạo yêu cầu hành động có định danh.
5. Thực hiện hành động bằng một thành phần điều phối.
6. Ghi nhận kết quả, lỗi và trạng thái xử lý.
7. Khi cần, cập nhật facts rồi chạy suy diễn lại.

Có thể biểu diễn luồng này:

~~~text
Sự kiện / dữ liệu đầu vào
          |
          v
   Facts và quan hệ
          |
          v
     Bộ suy diễn
          |
          v
  Kết luận / quyết định
          |
          v
  Kiểm tra chính sách
          |
          v
  Yêu cầu hành động có ID
          |
          v
  Bộ điều phối tác dụng phụ
          |
          v
  API / DB / Queue / Email
          |
          v
  Kết quả và trạng thái xử lý
~~~

Ranh giới giữa kết luận và hành động cho phép kiểm thử quy tắc độc lập. Cùng một tập facts có thể được dùng để trả lời nhiều câu hỏi hoặc mô phỏng một chính sách mà không thực sự gửi thông điệp hay cập nhật hệ thống bên ngoài.

### 8.1. Ví dụ: xác định đơn cần kiểm tra và tạo yêu cầu kiểm tra

Phần suy diễn có thể xác định đơn rủi ro:

~~~prolog
requires_review(Order) :-
    order(Order),
    order_status(Order, pending),
    order_amount(Order, Amount),
    Amount >= 10000000.
~~~

Truy vấn trả về danh sách đơn cần xem xét. Thành phần điều phối nhận danh sách đó và tạo yêu cầu review:

~~~text
for each Order in inferred_review_orders:
    command_id = stable_id("risk-review", Order.id)
    submit ReviewCommand(command_id, Order.id)
~~~

stable_id ở đây là ý tưởng về một định danh ổn định theo loại hành động và đối tượng. Bộ điều phối hoặc hệ thống nhận lệnh cần lưu dấu command_id để cùng một yêu cầu được gửi lại không tạo thêm yêu cầu nghiệp vụ trùng.

Nếu trạng thái đơn thay đổi sau khi suy diễn, thành phần thực hiện vẫn cần kiểm tra điều kiện hiện tại hoặc dùng một transaction/điều kiện cập nhật nguyên tử. Kết luận tại thời điểm T không bảo đảm trạng thái vẫn đúng tại thời điểm T+1.

### 8.2. Quyết định có thể được lưu như dữ liệu

Thay vì gọi API ngay trong quá trình suy diễn, hệ thống có thể lưu một decision record:

| Trường | Ý nghĩa |
|---|---|
| decision_id | Định danh duy nhất của kết luận |
| subject_id | Đối tượng được đánh giá |
| rule_version | Phiên bản bộ quy tắc |
| outcome | Kết luận như APPROVED hoặc REVIEW_REQUIRED |
| evidence | Các dữ kiện hỗ trợ kết luận |
| evaluated_at | Thời điểm đánh giá |
| status | Trạng thái chờ xử lý hoặc đã xử lý |

Decision record giúp giải thích vì sao hệ thống chọn một hành động. Nó cũng hỗ trợ audit và phát lại quy trình. Cần xác định thời hạn hiệu lực của quyết định: một kết luận cũ có thể không còn đúng khi facts thay đổi hoặc quy tắc được cập nhật.

## 9. Kiểm soát tác dụng phụ: idempotency, transaction và retry

Khi đã tách phần suy diễn và phần hành động, vẫn cần thiết kế an toàn cho việc thực thi.

### 9.1. Idempotency

Một hành động idempotent cho cùng trạng thái được xét khi thực hiện lặp lại. Ví dụ, đặt trạng thái tài nguyên thành ACTIVE nhiều lần có thể giữ nguyên trạng thái cuối. Tuy nhiên, hành động vẫn có thể ghi log hoặc phát thông điệp nhiều lần.

Một idempotency key giúp hệ thống nhận diện các lần gửi lại cùng một yêu cầu nghiệp vụ. Ví dụ, command_id có thể được lưu với unique constraint ở bảng lệnh. Khi nhận lại cùng ID, hệ thống trả kết quả cũ hoặc tiếp tục xử lý theo chính sách thay vì tạo hiệu ứng mới.

Idempotency không tự giải quyết mọi lỗi phân tán. Cần xác định phạm vi khóa, thời hạn lưu, kết quả khi cùng khóa nhưng payload khác nhau và cách xử lý request đang chạy.

### 9.2. Transaction và transactional outbox

Nếu một transaction vừa cập nhật trạng thái nghiệp vụ vừa cần phát sự kiện, việc ghi database và gửi message đến broker thường không thể được coi là một thao tác nguyên tử nếu hai hệ thống không chia sẻ giao dịch.

Transactional outbox là một mẫu phổ biến: trong cùng transaction database, ứng dụng cập nhật dữ liệu nghiệp vụ và ghi một hàng vào bảng outbox. Một tiến trình riêng đọc outbox và phát thông điệp. Sau khi phát thành công, nó đánh dấu hoặc ghi nhận tiến độ.

Mẫu này tránh tình huống database đã commit nhưng message bị mất do ứng dụng dừng trước khi gửi. Consumer vẫn nên hỗ trợ deduplication vì message có thể được phát lại sau lỗi hoặc timeout.

### 9.3. Retry cần hiểu kết quả không xác định

Nếu request timeout, client không nhất thiết biết hành động đã xảy ra hay chưa. Thử lại an toàn đòi hỏi idempotency hoặc một giao thức truy vấn trạng thái. Với thao tác không thể lặp, cần xử lý trạng thái “không rõ kết quả” và đối soát trước khi gửi lại.

Không nên đặt retry tùy tiện trong predicate suy diễn. Retry thuộc về tầng giao tiếp và thực thi hành động, nơi có thể quản lý timeout, backoff, giới hạn số lần, dead-letter và quan sát lỗi.

### 9.4. Thứ tự và quyền hạn

Nếu hành động B chỉ được thực hiện sau khi hành động A thành công, phụ thuộc đó phải được biểu diễn trong workflow hoặc bộ điều phối. Nếu một kết luận yêu cầu phê duyệt của con người, kết quả suy diễn chỉ nên tạo yêu cầu chờ duyệt. Bộ thực thi cần xác minh danh tính và quyền trước khi thực hiện.

Một quy tắc logic có thể chứng minh một đối tượng thỏa điều kiện, nhưng không tự cấp quyền thực hiện mọi hành động lên đối tượng đó.

## 10. Desired state: khai báo trạng thái đích, controller thực hiện thay đổi

Mô hình desired state cho thấy rõ sự khác nhau giữa mô tả trạng thái và hành động cụ thể. Người viết khai báo tài nguyên cần có, số bản sao hoặc cấu hình mong muốn. Controller quan sát trạng thái hiện tại, tính chênh lệch rồi thực hiện các thao tác để hệ thống hội tụ.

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

Tệp cấu hình mô tả trạng thái đích. Controller có thể tạo Pod, thay thế Pod lỗi, điều chỉnh số lượng hoặc thực hiện rollout. Các thao tác đó là tác dụng phụ trên cluster.

Controller có thể reconcile nhiều lần vì sự kiện mới, timeout hoặc trạng thái chưa hội tụ. Vì vậy, nó cần được thiết kế để có thể chạy lại an toàn. Việc áp dụng cùng một cấu hình nhiều lần không có nghĩa mỗi lần phải tạo mới toàn bộ tài nguyên; controller cần so sánh desired state với actual state và chỉ thực hiện thay đổi cần thiết.

Điều này tương tự kiến trúc logic: quy tắc xác định trạng thái hoặc kết luận mong muốn; một thành phần khác chịu trách nhiệm biến kết luận thành hành động có kiểm soát.

## 11. Java Stream: tính kết quả trước, thực hiện tác dụng phụ có chủ đích

Java Stream là một ví dụ nhỏ hơn về ranh giới này. Pipeline nên mô tả phép lọc và biến đổi trên dữ liệu:

~~~java
List<ReviewCommand> commands = orders.stream()
    .filter(Order::isPending)
    .filter(order -> order.amount().compareTo(limit) >= 0)
    .map(order -> new ReviewCommand(order.id()))
    .toList();
~~~

Đoạn code tạo danh sách lệnh cần xem xét. Các hàm filter và map nên không sửa nguồn hoặc trạng thái dùng chung.

Sau khi pipeline hoàn tất, tầng điều phối có thể gửi lệnh:

~~~java
for (ReviewCommand command : commands) {
    reviewService.submit(command);
}
~~~

Vòng lặp này thể hiện rõ nơi hành động được thực hiện. Có thể thêm transaction, retry, idempotency key và logging ở đây. Nếu dùng parallel stream với forEach để gọi API trực tiếp, cần quản lý giới hạn đồng thời, thứ tự, lỗi từng phần và tính lặp an toàn; không nên mặc định parallel stream là bộ điều phối tác dụng phụ.

## 12. Kiểm thử suy diễn và kiểm thử hành động riêng biệt

Hai phần có tiêu chí đúng khác nhau. Một bộ quy tắc có thể suy ra kết luận chính xác nhưng dịch vụ thực thi lệnh có lỗi. Ngược lại, dịch vụ có thể gửi lệnh thành công dựa trên một kết luận sai.

| Phần cần kiểm thử | Câu hỏi | Ví dụ kiểm tra |
|---|---|---|
| Facts và schema | Dữ liệu đầu vào có đúng cấu trúc và miền giá trị không? | Fact thiếu trường, khóa trùng, quan hệ mồ côi |
| Quy tắc | Kết luận có đúng với facts không? | Ví dụ suy diễn dương, trường hợp không có lời giải |
| Đệ quy và phủ định | Kết quả có hội tụ và phản ánh đúng phạm vi dữ liệu không? | Chu trình, dữ liệu đến muộn, phủ định phân tầng |
| Nhiều lời giải | Tập lời giải và thứ tự có đúng hợp đồng không? | Nhiều đường suy diễn, tie-break |
| Hành động | Đúng lệnh, đúng đối tượng và đúng quyền không? | Command payload, authorization |
| Retry và lặp | Gửi lại có tạo tác dụng phụ trùng không? | Cùng idempotency key, timeout sau khi server đã xử lý |
| Giao dịch | Trạng thái và sự kiện có nhất quán không? | Rollback, lỗi trước/sau khi commit |
| Phục hồi | Hệ thống tiếp tục được sau gián đoạn không? | Outbox chưa gửi, consumer xử lý lại |
| Audit | Có giải thích được kết luận và hành động không? | Rule version, evidence, command ID, trạng thái xử lý |

### 12.1. Kiểm thử quy tắc bằng ví dụ và thuộc tính

Với mỗi quy tắc, hãy tạo dữ liệu đủ để kiểm tra:

- Điều kiện đúng và kết luận phải xuất hiện.
- Một điều kiện sai và kết luận không được xuất hiện.
- Nhiều đường dẫn dẫn đến cùng kết luận.
- Dữ liệu trùng không làm kết quả sai.
- Chu trình hoặc quan hệ đệ quy không gây lặp vô hạn.
- Dữ liệu thiếu và giá trị biên được xử lý theo hợp đồng.

Nếu kết quả là tập quan hệ, hãy so sánh tập kết quả thay vì giả định thứ tự liệt kê. Nếu thứ tự có ý nghĩa, cần khai báo và kiểm tra tiêu chí thứ tự riêng.

### 12.2. Kiểm thử hành động bằng môi trường giả lập

Thành phần thực thi nên được kiểm tra riêng với mock hoặc sandbox cho API, queue và database. Cần thử lỗi trước khi gửi, timeout sau khi gửi, phản hồi lỗi, gửi lại cùng command ID và hai worker xử lý đồng thời cùng một lệnh.

Một test xác nhận API được gọi một lần trong tình huống bình thường chưa đủ để chứng minh hệ thống không gửi trùng khi retry hoặc phục hồi. Cần kiểm tra cơ chế idempotency tại nơi thực sự tiếp nhận hành động.

## 13. Những lỗi thiết kế thường gặp

- **Gọi API ngay trong predicate:** một truy vấn logic có thể được đánh giá nhiều lần hoặc trên nhiều nhánh, làm API nhận request trùng.
- **Ghi log nghiệp vụ trong lúc tìm lời giải:** backtracking hoặc tính toán lại có thể ghi nhiều log dù cuối cùng chỉ chọn một lời giải.
- **Dùng assert/retract như kho trạng thái không kiểm soát:** các lần truy vấn sau thấy trạng thái đã thay đổi, khiến kết quả phụ thuộc lịch sử chạy.
- **Dựa vào thứ tự lời giải đầu tiên:** engine có thể thay đổi chiến lược tìm kiếm; nếu ưu tiên quan trọng, cần khai báo tiêu chí.
- **Nhầm kết luận với quyền thực thi:** đủ điều kiện nghiệp vụ không tự động đồng nghĩa người gọi có quyền thay đổi tài nguyên.
- **Đặt tác dụng phụ trong consequence nhưng không kiểm soát agenda:** quy tắc có thể kích hoạt lại khi fact thay đổi hoặc được khôi phục.
- **Giả định exactly-once từ một lần gọi hàm:** timeout và retry trong hệ thống phân tán có thể khiến cùng lệnh được gửi lại.
- **Không lưu bằng chứng và phiên bản quy tắc:** khó giải thích vì sao quyết định được đưa ra sau khi dữ liệu hoặc quy tắc thay đổi.
- **Gộp kiểm thử suy diễn với kiểm thử tích hợp:** lỗi trong logic và lỗi khi gọi dịch vụ khó được cô lập.

## 14. Quy trình thiết kế một hệ thống dùng logic và hành động

1. **Xác định facts đầu vào.** Nêu nguồn dữ liệu, khóa, phạm vi, thời điểm và điều kiện hợp lệ.
2. **Viết quan hệ và quy tắc thuần.** Mỗi quy tắc cần diễn đạt rõ điều kiện để kết luận đúng; tránh I/O và cập nhật trạng thái trong quá trình suy diễn.
3. **Xác định ngữ nghĩa truy vấn.** Làm rõ cần một lời giải hay tất cả lời giải, có cần thứ tự hoặc tiêu chí ưu tiên không, phủ định dựa trên tập dữ liệu đầy đủ nào.
4. **Lưu hoặc giải thích kết luận.** Ghi nhận đối tượng, kết quả, phiên bản quy tắc và dữ kiện hỗ trợ khi quyết định cần audit.
5. **Tạo command riêng.** Mỗi hành động có loại, đối tượng, payload và định danh ổn định để hỗ trợ deduplication.
6. **Kiểm tra quyền và trạng thái hiện tại.** Xác nhận kết luận còn hiệu lực và người gọi được phép thực hiện hành động.
7. **Thực thi qua bộ điều phối.** Dùng transaction, outbox, retry và idempotency theo yêu cầu của hệ thống.
8. **Ghi nhận kết quả.** Lưu trạng thái thành công, thất bại hoặc chưa rõ; cung cấp khả năng đối soát và phục hồi.
9. **Kiểm thử hai lớp độc lập.** Kiểm thử tập kết luận và kiểm thử hành động trong các tình huống lỗi, retry và đồng thời.

## 15. Nguyên tắc ghi nhớ

Suy diễn quan hệ xác định điều gì đúng theo facts và rules. Hành động gây tác dụng phụ làm thay đổi trạng thái hoặc tương tác với thế giới bên ngoài. Suy diễn có thể được tính lại, tối ưu, lưu kết quả hoặc chạy song song; hành động cần kiểm soát số lần, thứ tự, quyền hạn, giao dịch và khả năng phục hồi.

Hãy giữ các quy tắc quan hệ thuần và dùng kết quả suy diễn làm đầu vào cho một tầng điều phối hành động. Khi một kết luận dẫn đến thay đổi dữ liệu, phát sự kiện hoặc gọi dịch vụ, hãy tạo yêu cầu có định danh, kiểm tra quyền và trạng thái hiện tại, rồi thực thi bằng cơ chế hỗ trợ idempotency và retry an toàn.

**Quy tắc nói điều gì có thể kết luận; bộ điều phối quyết định hành động nào được phép thực hiện và thực hiện ra sao.**
