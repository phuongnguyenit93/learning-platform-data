# Giới hạn biểu đạt, kết thúc và phạm vi thích hợp của Prolog, Datalog hoặc rule engine

Prolog, Datalog và rule engine cho phép mô tả quan hệ, sự kiện, điều kiện hoặc quy tắc để hệ thống suy diễn kết quả. Người viết tập trung vào điều gì đúng hoặc điều kiện nào cần thỏa; engine đảm nhiệm việc áp dụng quy tắc, tìm lời giải hoặc kích hoạt hành động theo cơ chế của nó.

Tuy nhiên, một mô hình khai báo không tự động giải quyết được mọi bài toán. Quy tắc có thể mô tả một quan hệ rất gọn nhưng chạy mãi không dừng, tạo ra quá nhiều lời giải, hoặc phụ thuộc vào thứ tự áp dụng quy tắc. Một rule engine có thể suy ra kết quả đúng nhưng kích hoạt một hành động nhiều lần nếu thiết kế vòng đời sự kiện không phù hợp. Một chương trình Prolog có thể đúng về mặt logic nhưng không tìm được lời giải do chiến lược tìm kiếm.

Khi chọn mô hình logic hoặc quy tắc, cần đánh giá ba câu hỏi:

- **Biểu đạt:** mô hình có thể diễn tả quan hệ và quy tắc cần thiết một cách rõ ràng không?
- **Kết thúc và chi phí:** engine có thể tìm kết quả trong thời gian, bộ nhớ và phạm vi dữ liệu chấp nhận được không?
- **Phạm vi phù hợp:** bài toán có thực sự là suy diễn quan hệ hoặc áp dụng quy tắc, hay chủ yếu là quy trình tuần tự, thao tác trạng thái và tác dụng phụ?

## 1. Ba mô hình cùng khai báo quy tắc nhưng có cách thực thi khác nhau

| Mô hình | Cách mô tả chính | Cách engine thường xử lý | Thế mạnh |
|---|---|---|---|
| Prolog | Sự kiện, quan hệ và luật Horn với biến logic. | Tìm kiếm lời giải bằng unification và backtracking; thứ tự mục tiêu có ảnh hưởng trong các triển khai phổ biến. | Biểu diễn quan hệ, truy vấn ngược, bài toán tìm kiếm và cấu trúc đệ quy. |
| Datalog | Các sự kiện và quy tắc suy diễn trên miền dữ liệu hữu hạn. | Tính điểm cố định (fixed point), thường dùng semi-naive evaluation để tránh suy diễn lại không cần thiết. | Truy vấn quan hệ đệ quy, phân tích phụ thuộc, đồ thị và dữ liệu liên kết. |
| Rule engine | Sự kiện/dữ kiện cùng tập luật điều kiện-hành động. | Thường dùng forward chaining, agenda và cơ chế giải quyết xung đột giữa các luật được kích hoạt. | Quy tắc nghiệp vụ, quyết định, phân loại và phản ứng theo sự kiện. |

Ba mô hình có thể cùng được gọi là khai báo, nhưng không có cùng ngữ nghĩa vận hành. Prolog thường tìm lời giải cho mục tiêu; Datalog suy ra tập quan hệ có thể dẫn xuất; rule engine thường kích hoạt các luật khi điều kiện khớp với dữ kiện trong working memory.

## 2. Giới hạn biểu đạt: mô hình nào diễn tả được điều gì?

### Prolog: quan hệ và truy vấn theo nhiều hướng

Trong Prolog, một quan hệ có thể được dùng để kiểm tra một cặp giá trị hoặc tìm giá trị còn thiếu:

~~~prolog
parent(ann, bob).
parent(bob, cara).

grandparent(X, Z) :-
    parent(X, Y),
    parent(Y, Z).
~~~

Truy vấn:

~~~prolog
?- grandparent(ann, Who).
~~~

có thể tìm ra Who = cara. Người viết khai báo quan hệ grandparent thông qua hai quan hệ parent; engine tìm cách thống nhất biến để thỏa mãn mục tiêu.

Điểm mạnh của biến logic là một quy tắc không nhất thiết chỉ dùng để tính đầu ra từ đầu vào đã biết. Tùy mục tiêu và nội dung luật, engine có thể tìm những giá trị chưa biết. Tuy nhiên, không phải mọi chương trình Prolog đều có thể đảo chiều mọi quan hệ một cách hiệu quả. Một predicate có thể hoạt động tốt khi một số đối số đã được xác định nhưng không kết thúc hoặc tìm kiếm quá rộng khi được gọi với các đối số đều chưa biết.

Prolog thực tế còn có built-in, arithmetic, cut, I/O và các predicate có tác dụng phụ. Khi dùng các thành phần này, chương trình có thể phụ thuộc nhiều hơn vào cách gọi và thứ tự thực thi. Vì vậy, không nên đánh đồng toàn bộ Prolog với một tập quan hệ thuần túy không có trạng thái.

### Datalog: quan hệ trên miền dữ liệu hữu hạn

Datalog thường dùng các luật không có hàm sinh cấu trúc tùy ý. Ví dụ quan hệ reachability:

~~~prolog
edge(a, b).
edge(b, c).
edge(c, d).

reachable(X, Y) :- edge(X, Y).
reachable(X, Z) :-
    reachable(X, Y),
    edge(Y, Z).
~~~

Từ các cạnh đã biết, hệ thống suy ra các cặp đỉnh có đường đi. Quy tắc đệ quy mô tả quan hệ bắc cầu mà không cần viết vòng lặp duyệt đồ thị cụ thể.

Trong Datalog function-free trên một cơ sở dữ liệu hữu hạn, với tập vị từ và hằng số hữu hạn, số fact có thể sinh ra cũng hữu hạn. Nếu dùng ngữ nghĩa chuẩn và quy tắc được giới hạn theo dạng an toàn, việc tính điểm cố định của các luật dương có thể kết thúc vì mỗi vòng chỉ bổ sung fact mới và số fact mới là hữu hạn.

Giới hạn này là một phần quan trọng của thiết kế Datalog: việc không cho phép tùy ý tạo ra các hằng số mới bằng hàm đệ quy giúp kiểm soát miền suy diễn. Một hệ thống mở rộng Datalog bằng function symbols, phép tính hoặc cơ chế sinh dữ liệu khác có thể mất bảo đảm kết thúc đó; cần xem chính xác ngôn ngữ con và ngữ nghĩa của engine.

### Rule engine: điều kiện nghiệp vụ và hành động

Một rule engine thường diễn tả điều kiện cần kiểm tra và hành động hoặc kết luận cần kích hoạt. Ví dụ:

~~~text
IF order.total >= 10_000_000
AND customer.riskLevel = "LOW"
THEN approvalRequired = false
~~~

Quy tắc này mô tả một quyết định nghiệp vụ. Engine có thể tìm các fact khớp điều kiện, tạo activation trên agenda rồi thực thi luật theo chính sách ưu tiên hoặc xung đột.

Khả năng biểu đạt phụ thuộc mạnh vào sản phẩm. Một số engine chủ yếu suy ra fact mới; một số cho phép gọi hàm Java, sửa working memory hoặc thực thi action tùy ý. Càng đưa nhiều hành động và trạng thái bên ngoài vào phần luật, việc suy luận về thứ tự, lặp, khả năng chạy lại và kiểm thử càng khó.

## 3. Vì sao quy tắc đúng vẫn có thể không kết thúc?

Tính đúng về logic và khả năng engine tìm được kết quả là hai vấn đề khác nhau. Một tập quy tắc có thể mô tả quan hệ đúng nhưng chiến lược thực thi vẫn đi vào nhánh tìm kiếm vô hạn hoặc tiếp tục tạo trạng thái mới.

### Prolog: thứ tự mục tiêu và tìm kiếm sâu

Prolog phổ biến dùng chiến lược SLD resolution với tìm kiếm depth-first và các mục tiêu trong thân luật được xét từ trái sang phải. Điều này khiến thứ tự các mục tiêu có thể ảnh hưởng mạnh đến khả năng kết thúc.

Ví dụ:

~~~prolog
edge(a, b).
edge(b, c).

path(X, Y) :- path(X, Z), edge(Z, Y).
path(X, Y) :- edge(X, Y).
~~~

Khi hỏi path(a, c), luật đệ quy đầu tiên gọi path(X, Z) trước khi giảm bài toán về một cạnh đã biết. Với thứ tự tìm kiếm depth-first, engine có thể đi sâu vào nhánh đệ quy mà không bao giờ tới luật cơ sở. Đây là ví dụ quy tắc được viết sai thứ tự cho chiến lược thực thi thông dụng.

Có thể đổi thứ tự luật:

~~~prolog
path(X, Y) :- edge(X, Y).
path(X, Y) :- edge(X, Z), path(Z, Y).
~~~

Luật cơ sở được thử trước và bước đệ quy tiến theo cạnh. Với đồ thị hữu hạn, không có chu trình gây lặp vô hạn trên đường tìm kiếm và dữ liệu phù hợp, cách viết này có thể tìm đường đi. Nếu đồ thị có chu trình, vẫn cần cân nhắc việc một truy vấn có thể sinh ra vô số đường đi hoặc lặp lại các trạng thái. Có thể dùng visited set, ràng buộc miền hoặc kỹ thuật tìm kiếm phù hợp để kiểm soát.

Ví dụ này cho thấy Prolog không chỉ có ý nghĩa logic; chiến lược tìm kiếm, thứ tự mục tiêu, thứ tự luật và cấu trúc dữ liệu cũng ảnh hưởng khả năng hoàn tất truy vấn.

### Datalog: đệ quy vẫn cần miền hữu hạn

Datalog dương, function-free trên dữ liệu hữu hạn có một lợi thế: số fact có thể suy ra hữu hạn. Engine lặp áp dụng luật cho đến khi không còn fact mới; khi đạt fixed point thì dừng.

Nhưng “kết thúc” không có nghĩa là “nhanh”. Một quan hệ reachability trên đồ thị lớn có thể tạo ra số lượng cặp rất lớn. Một phép join đệ quy thiếu chọn lọc có thể tiêu tốn nhiều CPU và bộ nhớ. Các engine thường tối ưu bằng semi-naive evaluation, indexing, magic sets hoặc chiến lược tương đương, nhưng chi phí vẫn phụ thuộc kích thước dữ liệu và cấu trúc quy tắc.

Khi thêm phủ định, cần ngữ nghĩa rõ ràng. Datalog với stratified negation phân tầng các quan hệ sao cho một tầng chỉ phủ định các quan hệ đã được xác định ở tầng thấp hơn. Nếu có chu trình phụ thuộc qua phủ định, ngữ nghĩa có thể không còn đơn giản hoặc không xác định theo cách triển khai. Không nên viết quy tắc phủ định tùy ý rồi giả định engine sẽ luôn tìm được một kết quả duy nhất.

### Rule engine: vòng kích hoạt có thể lặp mãi

Rule engine thường tạo activation khi điều kiện luật khớp dữ kiện. Nếu một luật thêm fact mới khiến chính nó hoặc luật khác tiếp tục khớp, agenda có thể liên tục nhận activation.

Ví dụ khái quát:

~~~text
Rule A:
  IF status = "NEW"
  THEN add fact status = "REVIEW"

Rule B:
  IF status = "REVIEW"
  THEN add fact status = "NEW"
~~~

Nếu engine không thay thế fact cũ, không đánh dấu luật đã xử lý hoặc không giới hạn chu kỳ, hai luật có thể kích hoạt qua lại. Một số engine có cơ chế refraction, no-loop, lock-on-active, agenda group hoặc kiểm soát activation; ý nghĩa chính xác phụ thuộc sản phẩm. Những cơ chế này cần được cấu hình và kiểm thử rõ ràng.

## 4. Đệ quy, phủ định và miền dữ liệu

Đệ quy là công cụ mạnh để diễn tả quan hệ bắc cầu, phân cấp, phụ thuộc và cấu trúc lồng nhau. Nhưng nó làm nảy sinh câu hỏi về miền dữ liệu và điều kiện dừng.

| Vấn đề | Câu hỏi cần trả lời |
|---|---|
| Luật cơ sở | Có trường hợp đơn giản để dừng đệ quy không? |
| Tiến triển | Mỗi lần đệ quy có làm bài toán nhỏ hơn hoặc tiến tới trạng thái mới hữu hạn không? |
| Miền dữ liệu | Engine có thể tạo giá trị mới vô hạn hay chỉ dùng miền hằng số hữu hạn? |
| Chu trình | Quan hệ có thể quay lại trạng thái đã gặp không? Nếu có, engine phát hiện và xử lý thế nào? |
| Phủ định | Phủ định được hiểu theo closed-world assumption, stratified negation hay ngữ nghĩa khác? |
| Trùng lặp | Engine có loại fact trùng hay có thể sinh lại cùng kết quả nhiều lần? |

### Closed-world assumption và dữ liệu không đầy đủ

Trong nhiều hệ logic hướng cơ sở dữ liệu, một fact không có trong tập dữ liệu được xem là không đúng theo closed-world assumption. Điều này hữu ích khi cơ sở dữ liệu được xem là nguồn sự thật đầy đủ cho miền đang xét.

Trong hệ thống thực tế, “không tìm thấy fact” có thể chỉ có nghĩa là dữ liệu chưa đồng bộ, chưa nhập hoặc người dùng không có quyền xem. Nếu dùng phủ định như thể dữ liệu chắc chắn đầy đủ, engine có thể suy ra kết luận sai về nghiệp vụ.

Ví dụ, không có fact approved(customer42) không nhất thiết có nghĩa khách hàng bị từ chối. Có thể hồ sơ chưa được xét. Cần biểu diễn riêng các trạng thái unknown, pending, approved và rejected nếu miền nghiệp vụ yêu cầu phân biệt.

### Negation as failure không giống phủ định cổ điển

Trong Prolog, not/1 hoặc cú pháp phủ định theo thất bại thường được hiểu là “không chứng minh được mục tiêu” trong chiến lược tìm kiếm hiện tại. Đây không nhất thiết là phủ định logic cổ điển. Nếu biến trong mục tiêu phủ định chưa được ràng buộc, kết quả có thể gây ngạc nhiên hoặc phụ thuộc thứ tự và chế độ gọi.

Ví dụ, để tìm người chưa có người giám hộ, cần xác định miền người trước rồi mới kiểm tra thiếu quan hệ:

~~~prolog
person(ann).
person(bob).
guardian(ann, carer1).

no_guardian(Person) :-
    person(Person),
    \+ guardian(Person, _).
~~~

Mục tiêu person(Person) tạo miền giá trị hữu hạn trước khi dùng phủ định. Đây là dạng sử dụng an toàn hơn trong nhiều chương trình Prolog so với việc gọi phủ định trên một biến hoàn toàn tự do.

## 5. Giới hạn về hiệu năng và khả năng dự đoán

Một quy tắc có thể ngắn nhưng tạo ra rất nhiều kết quả trung gian. Một truy vấn logic có thể đúng nhưng chậm vì:

- Join giữa nhiều quan hệ tạo ra lượng tổ hợp lớn.
- Luật đệ quy tạo nhiều fact trung gian trước khi hội tụ.
- Thiếu chỉ mục trên các vị từ hoặc thuộc tính thường dùng để nối.
- Thứ tự mục tiêu khiến Prolog tìm kiếm trong nhánh ít chọn lọc trước.
- Nhiều luật cùng khớp tạo ra agenda lớn.
- Một hành động có tác dụng phụ khiến engine không thể dễ dàng chạy lại hoặc tối ưu.
- Quy tắc bị kích hoạt lặp lại do dữ kiện thay đổi hoặc không có cơ chế khử trùng.

Các engine có cách tối ưu khác nhau. Prolog có thể dùng indexing theo đối số, tabling hoặc constraint solver tùy triển khai. Datalog có thể dùng semi-naive evaluation và indexing. Rule engine có thể dùng thuật toán Rete hoặc biến thể để tái sử dụng kết quả khớp điều kiện. Không nên giả định mọi engine đều có những tối ưu này hoặc có cùng giới hạn.

### Tabling trong Prolog

Tabling ghi nhớ kết quả của một lời gọi predicate theo các đối số, giúp tránh lặp lại việc giải cùng một bài toán con và hỗ trợ một số dạng đệ quy trái có chu trình. Ví dụ:

~~~prolog
:- table path/2.

path(X, Y) :- edge(X, Y).
path(X, Y) :- edge(X, Z), path(Z, Y).
~~~

Tabling có thể cải thiện khả năng kết thúc cho các truy vấn trên miền hữu hạn bằng cách tái sử dụng các lời gọi đã gặp. Đổi lại, engine cần lưu các câu trả lời trung gian và có thể dùng nhiều bộ nhớ. Tabling không tự động bảo đảm mọi chương trình kết thúc; nếu miền lời giải vô hạn hoặc built-in tạo giá trị mới liên tục, việc đánh giá vẫn có thể không kết thúc.

## 6. Rule engine và tác dụng phụ

Rule engine thường được dùng để biểu diễn quy tắc nghiệp vụ, nhưng cần phân biệt **suy ra kết luận** với **thực hiện hành động**.

Ví dụ, một luật có thể suy ra:

~~~text
IF customer.risk = "HIGH"
THEN decision = "MANUAL_REVIEW"
~~~

Kết luận decision có thể được lưu như một fact để các luật khác tiếp tục sử dụng. Một luật khác có thể gửi email hoặc tạo ticket. Hành động bên ngoài có tác dụng phụ và cần cơ chế bảo vệ riêng.

Nếu một rule engine gọi dịch vụ gửi email trực tiếp mỗi lần activation chạy, việc chạy lại phiên suy diễn có thể gửi trùng email. Nếu dữ kiện được nạp lại hoặc luật được kích hoạt lại sau lỗi, hành động có thể lặp. Một số nguyên tắc thiết kế:

- Ưu tiên suy ra quyết định hoặc command trước, rồi giao hành động cho thành phần xử lý riêng.
- Dùng khóa idempotency hoặc cơ chế chống gửi trùng cho hành động bên ngoài.
- Ghi nhận activation, trạng thái xử lý và kết quả hành động.
- Xác định rõ luật nào được phép sửa working memory và sửa theo cách nào.
- Tránh phụ thuộc vào thứ tự kích hoạt nếu thứ tự đó không được engine bảo đảm.
- Kiểm thử khi chạy lại, retry, nạp lại fact và xử lý lỗi giữa chừng.

Điều này giúp tách phần khai báo quy tắc khỏi quy trình có tác dụng phụ, đồng thời làm rõ hợp đồng giữa engine và hệ thống tích hợp.

## 7. Khi nào nên dùng Prolog, Datalog hoặc rule engine?

Không có một mô hình phù hợp cho mọi bài toán. Hãy chọn theo bản chất của câu hỏi cần giải.

| Bài toán | Mô hình thường phù hợp | Lý do |
|---|---|---|
| Tìm đường đi, quan hệ họ hàng, cấu trúc cây, bài toán tìm kiếm có biến logic | Prolog | Biểu diễn quan hệ tự nhiên và truy vấn để tìm giá trị chưa biết. |
| Phân tích phụ thuộc, reachability, truy vấn đồ thị và quan hệ đệ quy trên tập dữ liệu hữu hạn | Datalog | Tính điểm cố định trên các fact, phù hợp với quan hệ và đệ quy có miền hữu hạn. |
| Chính sách giá, phân loại rủi ro, quyết định đủ điều kiện, luật nghiệp vụ thay đổi thường xuyên | Rule engine | Tách tập luật nghiệp vụ khỏi phần điều phối ứng dụng và hỗ trợ kích hoạt theo dữ kiện. |
| Quy trình nhiều bước có timeout, retry, chờ người duyệt và gọi nhiều hệ thống | Workflow/process engine | Bản chất là điều phối trạng thái và hành động theo thời gian. |
| Tính toán số học tối ưu với hàm mục tiêu và ràng buộc | Constraint/optimization solver | Có mô hình biến, miền và hàm mục tiêu phù hợp cho tìm nghiệm tối ưu. |
| Truy vấn và tổng hợp dữ liệu quan hệ lưu trong DBMS | SQL | DBMS có optimizer, chỉ mục và engine thực thi dữ liệu quan hệ. |

### Prolog phù hợp khi cần truy vấn quan hệ và tìm kiếm

Chọn Prolog khi quan hệ giữa các đối tượng là trung tâm, cần truy vấn theo nhiều hướng, có cấu trúc đệ quy hoặc cần biểu diễn bài toán tìm kiếm. Cần hiểu chiến lược backtracking, thứ tự mục tiêu, chế độ gọi và giới hạn của predicate.

Nếu bài toán chủ yếu là cập nhật trạng thái liên tục, gọi API và quản lý tác vụ dài hạn, Prolog có thể không phải lựa chọn đơn giản nhất. Các tác dụng phụ và tích hợp bên ngoài cần được tổ chức cẩn thận.

### Datalog phù hợp khi cần suy diễn trên dữ liệu hữu hạn

Chọn Datalog khi dữ liệu là các quan hệ/fact, quy tắc đệ quy là trọng tâm và cần tính tập kết quả suy ra. Datalog hữu ích trong phân tích phụ thuộc, kiểm tra quyền, truy vấn đồ thị hoặc suy diễn trên metadata.

Cần kiểm tra ngôn ngữ Datalog cụ thể có hỗ trợ negation, aggregation, arithmetic, function symbols hoặc incremental evaluation không. Các phần mở rộng này ảnh hưởng ngữ nghĩa, tính kết thúc và khả năng tối ưu.

### Rule engine phù hợp khi quy tắc nghiệp vụ là phần thay đổi thường xuyên

Chọn rule engine khi nhiều quy tắc độc lập cùng đánh giá một tập fact, cần quản lý activation hoặc muốn chuyên gia nghiệp vụ có thể đọc và cập nhật quy tắc theo quy trình kiểm soát.

Cần xem cách engine giải quyết xung đột, thứ tự ưu tiên, vòng lặp, fact bị xóa/sửa, phiên suy diễn và tích hợp hành động. Nếu thứ tự quyết định kết quả, phải mô hình hóa rõ thứ tự đó trong hợp đồng hoặc chọn engine hỗ trợ chính sách cần thiết.

## 8. Cách thiết kế quy tắc để có thể kiểm soát

Một tập luật tốt cần làm rõ miền dữ liệu, điều kiện kích hoạt và cách tạo kết quả.

1. **Định nghĩa fact và miền giá trị.** Xác định loại đối tượng, khóa, kiểu dữ liệu và trạng thái có thể xuất hiện.
2. **Viết luật cơ sở trước.** Với đệ quy, xác định trường hợp dừng và điều kiện tiến triển.
3. **Giới hạn miền biến.** Trong Datalog, dùng quy tắc an toàn để biến xuất hiện trong head hoặc điều kiện phủ định được ràng buộc bởi miền hữu hạn thích hợp.
4. **Kiểm soát chu trình.** Xác định đồ thị quan hệ có thể có chu trình không, engine xử lý fact trùng hoặc trạng thái đã gặp thế nào.
5. **Xác định ngữ nghĩa phủ định.** Phân biệt dữ liệu không tồn tại với dữ liệu chưa biết hoặc chưa được nạp.
6. **Tách kết luận khỏi hành động.** Nếu luật cần gửi email, ghi dữ liệu hoặc gọi dịch vụ, xác định cách chống lặp và phục hồi lỗi.
7. **Ghi rõ thứ tự có ý nghĩa.** Không dựa vào thứ tự luật hoặc mục tiêu nếu engine không cam kết nó.
8. **Đo trên dữ liệu gần thực tế.** Kích thước fact, độ sâu đệ quy, số activation và bộ nhớ trung gian đều ảnh hưởng hiệu năng.

## 9. Kiểm thử tính đúng, tính kết thúc và tính ổn định

Kiểm thử logic/rule cần vượt qua việc kiểm tra một vài đầu ra mẫu. Nên kiểm tra các thuộc tính của toàn bộ mô hình.

### Kiểm thử ngữ nghĩa

- Fact nào là đầu vào, fact nào được suy ra?
- Có suy ra thừa hoặc bỏ sót quan hệ không?
- Quy tắc có xử lý đúng dữ liệu thiếu, giá trị biên và fact trùng không?
- Phủ định có tuân thủ giả định thế giới đóng hoặc chính sách unknown đã chọn không?
- Khi nhiều luật cùng khớp, kết quả có đúng theo chính sách ưu tiên không?

### Kiểm thử kết thúc

- Có trường hợp đệ quy không tới luật cơ sở không?
- Có chu trình làm Prolog tìm kiếm vô hạn hoặc rule engine kích hoạt lặp không?
- Datalog có miền hằng số hữu hạn và các luật có an toàn không?
- Khi mở rộng dữ liệu, số fact hoặc activation có tăng quá nhanh không?
- Tabling, cycle detection hoặc giới hạn thực thi có được cấu hình phù hợp không?

### Kiểm thử tác dụng phụ

- Chạy lại cùng bộ fact có tạo hành động trùng không?
- Retry sau lỗi có gửi email, tạo ticket hoặc ghi dữ liệu hai lần không?
- Thứ tự activation thay đổi có làm thay đổi trạng thái bên ngoài không?
- Dữ kiện được sửa hoặc rút lại thì kết luận cũ và hành động liên quan được xử lý ra sao?

### Kiểm thử hiệu năng và khả năng giải thích

- Đo thời gian suy diễn, số fact mới, số activation, số lời gọi và bộ nhớ.
- Xem engine có giải thích được luật nào tạo ra kết luận không.
- So sánh số lượng kết quả trung gian với số kết quả cuối cùng.
- Kiểm thử với dữ liệu lớn hơn và phân bố khác, không chỉ bộ dữ liệu nhỏ.
- Lưu lại phiên bản tập luật và dữ liệu đầu vào để có thể tái hiện quyết định.

## 10. Ví dụ lựa chọn mô hình theo cùng một nhu cầu

Giả sử hệ thống cần xác định người dùng có thể truy cập một tài nguyên hay không.

### Datalog: suy ra quan hệ quyền

~~~prolog
member(alice, engineering).
role(engineering, editor).
grants(editor, document42).

can_access(User, Resource) :-
    member(User, Team),
    role(Team, Role),
    grants(Role, Resource).
~~~

Mô hình này phù hợp để suy ra tập cặp người dùng-tài nguyên có quyền truy cập. Engine có thể tính quan hệ can_access từ các fact đã khai báo.

### Prolog: truy vấn một lời giải hoặc quan hệ

~~~prolog
can_access(User, Resource) :-
    member(User, Team),
    role(Team, Role),
    grants(Role, Resource).
~~~

Với Prolog, có thể hỏi người dùng Alice truy cập được tài nguyên nào hoặc ai truy cập được document42. Cần kiểm soát chế độ gọi và thứ tự tìm kiếm nếu quan hệ lớn hoặc có đệ quy.

### Rule engine: quyết định kèm điều kiện nghiệp vụ

~~~text
IF user is member of team
AND team has role "EDITOR"
AND resource classification <= user clearance
THEN decision = "ALLOW"
~~~

Rule engine phù hợp nếu quyết định còn phụ thuộc vào nhiều chính sách nghiệp vụ, ngoại lệ, ưu tiên và fact được nạp theo phiên. Nếu luật trực tiếp cấp quyền hoặc gọi dịch vụ, cần xác định transaction, idempotency và cách thu hồi quyết định cũ.

Ba ví dụ có vẻ gần nhau nhưng đầu ra và cách sử dụng khác nhau: Datalog thuận lợi để tính quan hệ quyền trên tập dữ liệu; Prolog thuận lợi cho truy vấn và tìm kiếm; rule engine thuận lợi cho quyết định theo tập luật nghiệp vụ và cơ chế kích hoạt.

## Ghi nhớ

Prolog, Datalog và rule engine đều có thể mô tả quy tắc, nhưng khả năng biểu đạt, chiến lược thực thi và bảo đảm kết thúc khác nhau. Prolog mạnh về quan hệ và tìm kiếm nhưng nhạy với thứ tự và backtracking; Datalog phù hợp với suy diễn đệ quy trên miền hữu hạn nhưng vẫn có thể tốn kém khi sinh nhiều fact; rule engine thuận tiện cho chính sách nghiệp vụ nhưng cần kiểm soát agenda, chu trình và tác dụng phụ. Hãy chọn mô hình theo loại quan hệ hoặc quyết định cần biểu diễn, miền dữ liệu, ngữ nghĩa phủ định, yêu cầu kết thúc và cách kiểm thử hành vi khi chạy lại.
