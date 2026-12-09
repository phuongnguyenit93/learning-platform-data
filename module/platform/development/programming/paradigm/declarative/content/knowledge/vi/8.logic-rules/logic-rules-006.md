# Phủ định, giả định thế giới đóng và dữ liệu chưa biết

Trong lập trình logic và hệ thống quy tắc, một sự kiện không xuất hiện trong cơ sở tri thức có thể mang nhiều ý nghĩa. Nó có thể là sai, có thể chưa được biết, hoặc đơn giản là chưa được nạp vào hệ thống. Cách diễn giải sự vắng mặt này quyết định ý nghĩa của phép phủ định và có thể làm thay đổi kết quả suy luận.

Hai giả định thường gặp là **giả định thế giới đóng (Closed World Assumption - CWA)** và **giả định thế giới mở (Open World Assumption - OWA)**. Theo CWA, trong một phạm vi dữ liệu được coi là đầy đủ, điều không chứng minh được có thể được xem là sai. Theo OWA, việc không tìm thấy bằng chứng không đủ để kết luận sai; kết quả vẫn có thể là chưa biết.

Đối với lập trình khai báo, đây là một phần của hợp đồng ngữ nghĩa. Một quy tắc như “cho phép nếu không có lệnh cấm” chỉ an toàn khi hệ thống biết dữ liệu lệnh cấm đã đầy đủ trong phạm vi cần xét. Nếu dữ liệu còn đang đồng bộ, sự vắng mặt của lệnh cấm có thể chỉ phản ánh việc chưa nhận được thông tin.

## 1. Ba trạng thái nhận thức: đúng, sai và chưa biết

Khi đánh giá một mệnh đề như “Alice đang bị đình chỉ”, cần phân biệt ít nhất ba trạng thái:

| Trạng thái | Ý nghĩa | Bằng chứng có thể có |
|---|---|---|
| Đúng (true) | Có căn cứ khẳng định mệnh đề | Có sự kiện đình chỉ hợp lệ |
| Sai (false) | Có căn cứ hoặc quy ước đủ mạnh để kết luận mệnh đề không đúng | Có xác nhận không đình chỉ, hoặc nguồn dữ liệu đầy đủ không có sự kiện đình chỉ |
| Chưa biết (unknown) | Chưa đủ thông tin để kết luận đúng hay sai | Chưa đồng bộ, thiếu hồ sơ, dữ liệu hết hạn hoặc chưa xác minh |

Một cơ sở dữ liệu quy tắc đơn giản thường chỉ lưu các sự kiện dương, ví dụ:

~~~prolog
registered(alice).
registered(binh).
suspended(binh).
~~~

Ta có bằng chứng rằng Bình đã đăng ký và đang bị đình chỉ. Không có sự kiện suspended(alice). Tuy nhiên, chỉ nhìn vào ba dòng dữ liệu này chưa thể biết Alice chắc chắn không bị đình chỉ hay thông tin đình chỉ của Alice chưa được nhập vào.

Nếu nguồn dữ liệu được cam kết là đầy đủ cho mọi hồ sơ đăng ký trong một thời điểm xác định, có thể chọn CWA và xem sự vắng mặt là sai. Nếu dữ liệu đến từ nhiều hệ thống và chưa bảo đảm đồng bộ, nên giữ trạng thái chưa biết.

Điểm cần nhớ là **thiếu bằng chứng về một mệnh đề không tự động là bằng chứng cho mệnh đề phủ định**. Một hệ thống chỉ được chuyển từ unknown sang false khi ngữ nghĩa hoặc hợp đồng dữ liệu cho phép.

## 2. Phủ định tường minh và phủ định mặc định

Trong logic cổ điển, phủ định một mệnh đề là một mệnh đề riêng. Ví dụ:

- suspended(alice): Alice bị đình chỉ.
- not suspended(alice): Alice không bị đình chỉ.

Nếu hệ thống hỗ trợ phủ định tường minh, hai thông tin này có thể được lưu riêng. Khi không có thông tin nào, trạng thái có thể vẫn là chưa biết.

Trong lập trình logic, một cách phủ định khác thường được dùng là **phủ định theo thất bại (negation as failure - NAF)**. Một mục tiêu phủ định được xem là thành công nếu hệ thống không chứng minh được mục tiêu dương tương ứng sau khi tìm kiếm theo quy tắc của engine.

Trong Prolog, toán tử phổ biến là \+:

~~~prolog
registered(alice).
registered(binh).
suspended(binh).

eligible(X) :-
    registered(X),
    \+ suspended(X).
~~~

Khi truy vấn:

~~~prolog
?- eligible(X).
~~~

Hệ thống tìm người đã đăng ký, rồi kiểm tra không chứng minh được suspended(X). Vì registered(X) được xét trước và gán X lần lượt thành alice, binh, phép phủ định được kiểm tra trên từng người đã xác định. Với tập dữ liệu hiện tại, Alice được xem là eligible còn Bình bị loại.

### NAF không phải phủ định tường minh

Toán tử \+ trong Prolog có nghĩa là không chứng minh được mục tiêu dương theo chương trình và dữ liệu đang chạy. Nó không tạo ra một sự kiện mới nói rằng Alice đã được xác nhận là không bị đình chỉ.

Sự khác biệt này quan trọng:

- **Phủ định tường minh:** hệ thống có thông tin xác nhận mệnh đề âm.
- **NAF:** phép chứng minh mệnh đề dương thất bại theo cách tìm kiếm của engine.
- **CWA:** chính sách ngữ nghĩa cho phép diễn giải sự vắng mặt của sự kiện như sai trong một phạm vi được xác định.

NAF thường được sử dụng cùng CWA trong cơ sở dữ liệu logic hữu hạn, nhưng hai khái niệm không đồng nhất. NAF mô tả cơ chế suy luận; CWA mô tả giả định về mức độ đầy đủ của tri thức.

## 3. Giả định thế giới đóng (CWA)

Theo CWA, nếu một mệnh đề không có trong cơ sở dữ liệu và cơ sở dữ liệu được coi là đầy đủ đối với mệnh đề đó, hệ thống có thể kết luận mệnh đề sai.

Có thể mô tả trực giác:

~~~text
Nếu dữ liệu đầy đủ cho phạm vi P:
    P(x) có trong dữ liệu   -> P(x) đúng
    P(x) không có trong dữ liệu -> P(x) sai
~~~

Ví dụ, một hệ thống quản lý quyền có bảng đầy đủ về các quyền đã cấp. Nếu không có dòng tương ứng với quyền REPORT_EXPORT của người dùng, chính sách có thể coi người dùng chưa được cấp quyền đó.

~~~sql
SELECT u.user_id
FROM app_user u
WHERE NOT EXISTS (
    SELECT 1
    FROM user_permission p
    WHERE p.user_id = u.user_id
      AND p.permission_code = 'REPORT_EXPORT'
);
~~~

Truy vấn diễn đạt “không có bản ghi cấp quyền tương ứng”. Nếu bảng user_permission là nguồn có thẩm quyền và đầy đủ cho phạm vi người dùng, kết quả có thể được dùng để kết luận quyền chưa được cấp.

### CWA phải có phạm vi

Không nên áp dụng CWA cho toàn bộ hệ thống một cách mặc định. Hãy xác định:

- **Predicate nào đầy đủ?** Ví dụ danh sách quyền đã cấp có thể đầy đủ, nhưng danh sách sự cố đang diễn ra có thể chưa đầy đủ.
- **Đầy đủ cho đối tượng nào?** Có thể chỉ hoàn chỉnh cho khách hàng đã được xác minh, không phải mọi người dùng tiềm năng.
- **Đầy đủ đến thời điểm nào?** Dữ liệu có thể đầy đủ đến cuối ngày hôm qua nhưng chưa bao gồm sự kiện hôm nay.
- **Ai chịu trách nhiệm xác nhận?** Cần biết hệ thống nguồn hoặc quy trình nào bảo đảm dữ liệu không thiếu.

Một bảng có thể đầy đủ cho một batch đã hoàn tất nhưng chưa đầy đủ cho batch đang chạy. Vì vậy, việc thiếu một dòng chỉ có thể được diễn giải là false khi biết trạng thái hoàn tất và phạm vi của batch.

## 4. Giả định thế giới mở (OWA)

Theo OWA, nếu cơ sở tri thức không chứa mệnh đề P(x), ta không suy ra not P(x). Mệnh đề có thể đúng hoặc sai trong thực tế; hệ thống chưa có đủ thông tin để quyết định.

Ví dụ, một hệ thống tra cứu doanh nghiệp chỉ lưu các công ty đã được đối tác gửi lên. Nếu không tìm thấy công ty X trong danh mục, không thể kết luận công ty X không tồn tại. Có thể công ty chưa được đối tác cung cấp hoặc chưa được đồng bộ.

OWA phù hợp với:

- Knowledge graph và cơ sở tri thức hợp nhất từ nhiều nguồn.
- Dữ liệu liên kết mà mỗi nguồn chỉ mô tả một phần thế giới.
- Hồ sơ đang được cập nhật hoặc xác minh.
- Hệ thống phân tán có độ trễ đồng bộ.
- Quy trình cần phân biệt “không đủ thông tin” với “đã xác nhận không”.

### Một ví dụ về quyết định

Giả sử quy tắc nghiệp vụ là “chỉ phê duyệt hồ sơ nếu người nộp không nằm trong danh sách cấm”.

Nếu danh sách cấm được đồng bộ đầy đủ và có dấu xác nhận hoàn tất, có thể áp dụng CWA cho danh sách đó. Nếu danh sách chưa đồng bộ xong, không tìm thấy người nộp trong danh sách chưa đủ để phê duyệt.

Một mô hình trạng thái rõ ràng có thể là:

| Trạng thái kiểm tra | Ý nghĩa | Hành động |
|---|---|---|
| BLOCKED | Có bằng chứng người nộp nằm trong danh sách cấm | Từ chối hoặc chuyển xử lý theo chính sách |
| CLEAR | Nguồn dữ liệu đầy đủ và không có bản ghi cấm | Có thể tiếp tục xét duyệt |
| UNKNOWN | Chưa có kết quả đáng tin cậy hoặc nguồn chưa hoàn tất | Chờ dữ liệu hoặc yêu cầu xác minh |

Mô hình ba trạng thái tránh việc coi một truy vấn không tìm thấy dòng là kết luận an toàn khi dữ liệu nguồn có thể chưa đầy đủ.

## 5. Phủ định theo thất bại trong Prolog: thứ tự và biến an toàn

NAF là một cơ chế vận hành. Trong Prolog, mục tiêu phủ định thường được đánh giá bằng cách thử chứng minh mục tiêu bên trong. Nếu chứng minh thất bại, NAF thành công.

Quay lại ví dụ:

~~~prolog
eligible(X) :-
    registered(X),
    \+ suspended(X).
~~~

Thứ tự mục tiêu có ý nghĩa thực tế. registered(X) tạo các giá trị X trước; sau đó \+ suspended(X) kiểm tra từng giá trị cụ thể.

Một quy tắc như sau có thể không làm điều người viết mong đợi:

~~~prolog
eligible(X) :-
    \+ suspended(X).
~~~

Ở đây X chưa được gán giá trị khi phép phủ định chạy. Hệ thống có thể thử mục tiêu suspended(X) với biến tự do. Nếu tìm được bất kỳ người bị đình chỉ nào, mục tiêu phủ định thất bại; nếu không tìm được, nó có thể thành công mà không sinh ra danh sách những người đủ điều kiện.

Trường hợp gọi NAF trên mục tiêu còn biến tự do thường được gọi là **floundering** trong thảo luận về logic programming. Một số hệ thống cảnh báo hoặc hạn chế trường hợp này; hành vi cụ thể phụ thuộc engine.

Quy tắc thực hành là **ràng buộc miền của biến trước khi phủ định**:

~~~prolog
eligible(X) :-
    registered(X),
    \+ suspended(X).
~~~

Đồng thời, cần bảo đảm miền registered(X) là miền hữu hạn hoặc có chiến lược tìm kiếm phù hợp. Việc đảo thứ tự mục tiêu có thể làm thay đổi hành vi vận hành ngay cả khi người đọc nghĩ rằng hai điều kiện là một phép AND không thứ tự.

## 6. Phủ định trong SQL và giá trị NULL

SQL có cách xử lý riêng đối với dữ liệu chưa biết thông qua NULL và logic ba giá trị (three-valued logic). Một biểu thức logic có thể nhận:

- TRUE: đúng.
- FALSE: sai.
- UNKNOWN: chưa xác định, thường do phép so sánh có liên quan đến NULL.

Ví dụ:

~~~sql
SELECT *
FROM customer
WHERE email = NULL;
~~~

Điều kiện trên không kiểm tra được email rỗng theo cách mong muốn. So sánh bằng NULL tạo UNKNOWN. Cần dùng:

~~~sql
SELECT *
FROM customer
WHERE email IS NULL;
~~~

### NOT không biến UNKNOWN thành TRUE

Trong logic ba giá trị:

| Biểu thức | Kết quả |
|---|---|
| NOT TRUE | FALSE |
| NOT FALSE | TRUE |
| NOT UNKNOWN | UNKNOWN |

Điều kiện WHERE chỉ giữ các dòng có biểu thức TRUE; dòng FALSE và UNKNOWN đều bị loại.

Ví dụ:

~~~sql
SELECT customer_id
FROM customer
WHERE status <> 'SUSPENDED';
~~~

Khách hàng có status là NULL không xuất hiện trong kết quả, bởi vì NULL <> 'SUSPENDED' là UNKNOWN chứ không phải TRUE. Nếu nghiệp vụ muốn lấy cả các dòng chưa có status, cần viết rõ:

~~~sql
SELECT customer_id
FROM customer
WHERE status <> 'SUSPENDED'
   OR status IS NULL;
~~~

Điều này không có nghĩa NULL luôn phải được coi là hợp lệ. Cần xác định ý nghĩa nghiệp vụ của dữ liệu chưa biết rồi biểu đạt điều kiện tương ứng.

### NOT EXISTS và NOT IN

Khi tìm các bản ghi không có quan hệ tương ứng, NOT EXISTS thường thể hiện ý định rõ:

~~~sql
SELECT c.candidate_id
FROM candidate c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_candidate b
    WHERE b.candidate_id = c.candidate_id
);
~~~

Truy vấn chọn ứng viên không có dòng khớp trong blocked_candidate. Nó phù hợp để diễn đạt anti-join và tránh một bẫy thường gặp của NOT IN.

Xét truy vấn:

~~~sql
SELECT c.candidate_id
FROM candidate c
WHERE c.candidate_id NOT IN (
    SELECT b.candidate_id
    FROM blocked_candidate b
);
~~~

Nếu tập kết quả con chứa NULL, phép so sánh với các giá trị không khớp có thể trở thành UNKNOWN. Khi đó truy vấn NOT IN có thể không trả về dòng nào như người viết dự định. Nếu dùng NOT IN, cần bảo đảm cột trong tập con không chứa NULL hoặc lọc NULL một cách có chủ đích.

NOT EXISTS vẫn cần được xem xét theo ý nghĩa khóa. Nếu c.candidate_id có thể NULL, điều kiện so sánh bằng trong truy vấn con không tìm thấy dòng khớp và NOT EXISTS có thể trả TRUE cho ứng viên đó. Nếu nghiệp vụ yêu cầu khóa phải có giá trị, hãy thêm c.candidate_id IS NOT NULL hoặc đặt ràng buộc NOT NULL ở schema.

### LEFT JOIN ... IS NULL

Một cách khác để viết anti-join:

~~~sql
SELECT c.candidate_id
FROM candidate c
LEFT JOIN blocked_candidate b
    ON b.candidate_id = c.candidate_id
WHERE b.candidate_id IS NULL;
~~~

Điều kiện IS NULL cần kiểm tra trên một cột phía phải chắc chắn không NULL đối với bản ghi đã khớp, thường là khóa chính. Nếu chọn nhầm một cột nullable, truy vấn có thể nhầm bản ghi đã khớp với bản ghi không có đối tác.

## 7. Không biết khác với không áp dụng và chưa nhận dữ liệu

Trong hệ thống thực tế, một trường trống có thể mang nhiều ý nghĩa:

- Chưa biết: chưa có đủ thông tin để xác định.
- Không áp dụng: thuộc tính không có ý nghĩa với loại đối tượng này.
- Chưa được cung cấp: nguồn chưa gửi dữ liệu.
- Đang chờ xác minh: đã nhận dữ liệu nhưng chưa xác nhận.
- Không tồn tại: đã kiểm tra nguồn đầy đủ và xác nhận không có.

SQL NULL thường không phân biệt đầy đủ các ý nghĩa này. Nếu chúng ảnh hưởng đến quy tắc, nên mô hình hóa bằng trạng thái hoặc metadata riêng.

Ví dụ, thay vì chỉ lưu cột verification_date có thể NULL, hệ thống có thể lưu thêm verification_status:

~~~text
verification_status:
    PENDING
    VERIFIED
    NOT_APPLICABLE
    REJECTED
~~~

Ngày xác minh chỉ có giá trị khi trạng thái phù hợp. Quy tắc có thể yêu cầu:

~~~text
approve(application) nếu:
    verification_status = VERIFIED
    và các điều kiện khác đều thỏa mãn
~~~

Như vậy, hệ thống không phải suy đoán “chưa có ngày xác minh” có nghĩa là đã xác nhận hay chưa từng được kiểm tra.

## 8. CWA trong hệ thống dữ liệu phân tán và dữ liệu theo thời gian

Giả định dữ liệu đầy đủ thường phụ thuộc vào thời điểm. Ví dụ, dịch vụ nhận danh sách giao dịch từ một nguồn bên ngoài theo batch. Trong khi batch chưa hoàn tất, một giao dịch chưa xuất hiện có thể đang trên đường truyền. Nếu áp dụng CWA ngay, hệ thống có thể kết luận nhầm rằng giao dịch không tồn tại.

Một quy trình an toàn hơn cần metadata về độ đầy đủ:

- Mã batch hoặc watermark cho biết dữ liệu đã xử lý đến đâu.
- Trạng thái nguồn: RUNNING, COMPLETE, FAILED.
- Thời điểm đồng bộ gần nhất.
- Phạm vi dữ liệu được xác nhận, chẳng hạn tenant, ngày nghiệp vụ hoặc phân vùng.
- Cơ chế phát hiện bản ghi đến muộn và cập nhật kết luận trước đó.

Ví dụ, chỉ kết luận “không có giao dịch trong ngày” khi nguồn đã xác nhận batch của ngày đó COMPLETE và watermark đã đi qua cuối ngày nghiệp vụ. Trước thời điểm ấy, kết quả nên là PENDING/UNKNOWN.

Đây là một điểm quan trọng khi kết hợp logic khai báo với event processing: absence trong snapshot hiện tại không đồng nghĩa absence vĩnh viễn. Một sự kiện đến muộn có thể làm thay đổi kết luận trước đó, vì vậy cần quy tắc sửa kết quả hoặc phát lại suy luận.

## 9. Phủ định đệ quy và quy tắc có chu trình

Các hệ luật đơn giản thường dễ hiểu khi phủ định chỉ tham chiếu đến những quan hệ đã được tính ở tầng thấp hơn. Khi một quy tắc phủ định phụ thuộc ngược lại vào chính kết quả đang suy luận, hệ thống có thể gặp chu trình phủ định.

Ví dụ về hai quy tắc phụ thuộc lẫn nhau:

~~~prolog
p :- \+ q.
q :- \+ p.
~~~

Nếu p đúng thì q không được chứng minh; nếu q đúng thì p không được chứng minh. Chương trình có thể có nhiều mô hình ổn định hoặc không có kết luận hai giá trị đơn giản tùy ngữ nghĩa mà engine áp dụng. Theo well-founded semantics, những mệnh đề trong chu trình kiểu này có thể được đánh giá là undefined.

Một cách thiết kế phổ biến là dùng **stratified negation**: chia quan hệ thành các tầng, và một quy tắc chỉ phủ định quan hệ ở tầng thấp hơn. Nhờ đó, hệ thống tính xong các quan hệ nền rồi mới áp dụng phủ định ở tầng trên.

Ví dụ:

~~~prolog
registered(alice).
registered(binh).
suspended(binh).

eligible(X) :-
    registered(X),
    \+ suspended(X).

can_receive_offer(X) :-
    eligible(X),
    verified_contact(X).
~~~

Ở đây eligible phụ thuộc vào registered và suspended; can_receive_offer phụ thuộc vào eligible và verified_contact. Nếu không có quy tắc ngược từ suspended hoặc registered quay lại phủ định eligible, cấu trúc phụ thuộc dễ phân tầng và giải thích hơn.

Không phải mọi hệ luật đều dùng cùng một ngữ nghĩa cho phủ định đệ quy. Cần đọc tài liệu engine về stable models, well-founded semantics hoặc các giới hạn stratification trước khi dựa vào kết quả.

## 10. Chọn CWA hay OWA theo hợp đồng dữ liệu

| Tình huống | Giả định phù hợp | Lý do |
|---|---|---|
| Bảng quyền truy cập là nguồn có thẩm quyền, đồng bộ hoàn tất | CWA trong phạm vi bảng và snapshot | Không có dòng cấp quyền nghĩa là chưa được cấp |
| Danh mục tổng hợp từ nhiều đối tác, dữ liệu có thể thiếu | OWA | Không tìm thấy chưa chứng minh đối tượng không tồn tại |
| Batch nhập liệu đang chạy | OWA hoặc trạng thái pending | Dữ liệu chưa hoàn tất |
| Danh sách cấm có dấu xác nhận hoàn tất theo kỳ | CWA trong kỳ và phạm vi đã xác nhận | Có thể diễn giải absence theo chính sách |
| Hồ sơ đang xác minh | Unknown tường minh | Chưa thể kết luận đạt hay không đạt |
| Quan hệ trong knowledge graph mở | Thường là OWA | Mỗi nguồn chỉ mô tả một phần thế giới |

Không nhất thiết toàn hệ thống chỉ dùng một giả định. Một dịch vụ có thể áp dụng CWA cho bảng phân quyền nội bộ, OWA cho thông tin doanh nghiệp bên ngoài và trạng thái pending cho dữ liệu chưa đồng bộ.

### Câu hỏi trước khi dùng phủ định

1. Nguồn dữ liệu nào được xem là có thẩm quyền?
2. Dữ liệu có đầy đủ cho predicate, đối tượng và khoảng thời gian đang xét không?
3. Có tín hiệu hoặc metadata xác nhận nguồn đã hoàn tất không?
4. Nếu không tìm thấy sự kiện, nghiệp vụ muốn kết luận false hay unknown?
5. Nếu dữ liệu đến muộn, kết luận trước đó có cần được tính lại không?
6. Phép phủ định đang là phủ định tường minh, NAF hay điều kiện chống tồn tại trong SQL?
7. Biến trong mục tiêu phủ định đã được ràng buộc an toàn chưa?
8. Có chu trình phụ thuộc qua phủ định không?

## 11. Kiểm thử phủ định và dữ liệu chưa biết

Kiểm thử chỉ với trường hợp “có bản ghi” là chưa đủ. Cần tạo dữ liệu cho từng trạng thái:

| Trường hợp | Dữ liệu đầu vào | Kết quả cần xác nhận |
|---|---|---|
| Có bằng chứng dương | Có sự kiện suspended | Quy tắc không được xem đối tượng là eligible |
| Không có bằng chứng, nguồn đầy đủ | Không có suspended và nguồn đã COMPLETE | CWA có thể cho phép kết luận clear |
| Không có bằng chứng, nguồn chưa đầy đủ | Không có suspended nhưng batch còn RUNNING | Kết quả phải là unknown/pending nếu nghiệp vụ yêu cầu |
| Có phủ định tường minh | Có xác nhận not suspended | Phân biệt với trường hợp chỉ không tìm thấy sự kiện dương |
| Dữ liệu đến muộn | Kết luận clear trước đó, sau đó nhận sự kiện suspended | Quy tắc cập nhật hoặc thu hồi kết luận đúng |
| Giá trị NULL trong SQL | Cột tham gia điều kiện có NULL | Kiểm tra UNKNOWN, NOT IN và NOT EXISTS |
| Biến tự do trong NAF | Gọi phủ định trước khi ràng buộc biến | Phát hiện floundering hoặc hành vi ngoài ý muốn |
| Chu trình phủ định | Các quy tắc phụ thuộc phủ định lẫn nhau | Kết quả theo đúng semantics của engine |

Nên kiểm tra cả kết quả lẫn lý do kết luận. Log hoặc provenance có thể cho biết một quyết định dựa trên sự kiện nào, nguồn nào đã hoàn tất và giả định CWA nào được áp dụng. Điều này giúp giải thích tại sao một đối tượng được coi là clear thay vì chỉ nhìn thấy kết quả cuối.

## 12. Những ngộ nhận cần tránh

- **Không tìm thấy nghĩa là không tồn tại.** Chỉ đúng khi nguồn và phạm vi được coi là đầy đủ theo CWA.
- **NAF là phủ định logic cổ điển.** NAF chỉ nói rằng engine không chứng minh được mục tiêu dương theo quy trình suy luận của nó.
- **NULL có nghĩa là false.** Trong SQL, NULL thường làm phép so sánh thành UNKNOWN.
- **NOT IN và NOT EXISTS luôn tương đương.** NULL trong tập kết quả con có thể làm NOT IN cho kết quả khác.
- **CWA phải áp dụng cho toàn hệ thống.** Có thể và thường nên giới hạn giả định theo predicate, nguồn, phạm vi và thời điểm.
- **Dữ liệu thiếu chỉ là vấn đề kỹ thuật.** Nếu quyết định nghiệp vụ dựa vào sự vắng mặt, độ đầy đủ của dữ liệu là một phần của chính sách.
- **Đổi thứ tự mục tiêu Prolog không ảnh hưởng.** NAF trên biến chưa được ràng buộc có thể thay đổi kết quả hoặc gây floundering.
- **Một kết luận âm là vĩnh viễn.** Trong hệ thống phân tán, dữ liệu đến muộn có thể làm kết luận phải thay đổi.

## Kết luận

Phủ định trong hệ thống khai báo phụ thuộc vào cách diễn giải sự vắng mặt của dữ liệu. CWA cho phép xem điều không có trong nguồn dữ liệu đầy đủ là sai; OWA giữ nó ở trạng thái chưa biết cho đến khi có bằng chứng. Negation as failure là cơ chế suy luận thường dùng trong logic programming, còn SQL biểu diễn một phần sự chưa biết qua NULL và logic ba giá trị. Hãy xác định phạm vi dữ liệu đầy đủ, phân biệt false với unknown, ràng buộc biến trước khi phủ định và kiểm thử cả trường hợp dữ liệu đến muộn. Khi đó, các quy tắc âm mới phản ánh đúng hợp đồng nghiệp vụ thay vì biến thiếu dữ liệu thành một quyết định sai.
