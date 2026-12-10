# Chọn dữ liệu nguồn để quan hệ biến đổi có ý nghĩa

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử dựa trên quan hệ biến đổi (metamorphic testing) hữu ích khi khó xác định chính xác đầu ra cho từng đầu vào, nhưng ta biết kết quả phải thay đổi hoặc được giữ nguyên như thế nào khi đầu vào được biến đổi theo một quy tắc xác định. Cách kiểm thử này không loại bỏ nhu cầu có oracle; nó dùng một quan hệ giữa nhiều lần chạy làm oracle.

Chất lượng của test phụ thuộc rất nhiều vào dữ liệu nguồn. Nếu dữ liệu quá đơn giản, phép biến đổi không thực sự thay đổi điều gì, hoặc các điều kiện của quan hệ không được thỏa mãn, test có thể PASS dù implementation sai. Ngược lại, nếu chọn dữ liệu ngoài miền áp dụng, test có thể báo lỗi giả vì quan hệ vốn không được bảo đảm cho trường hợp đó.

Bài học này hướng dẫn cách chọn dữ liệu nguồn và dữ liệu sau biến đổi để quan hệ metamorphic có ý nghĩa: xác định miền hợp lệ, điều kiện tiên quyết, yếu tố cần làm lộ, trường hợp suy biến, giá trị biên, trạng thái dữ liệu và các assertion giữa nhiều lần chạy.

## 1. Metamorphic relation cần dữ liệu nào?

Một test metamorphic thường có bốn thành phần:

1. **Source input (dữ liệu nguồn):** đầu vào ban đầu thuộc miền dữ liệu mà chức năng hỗ trợ.
2. **Transformation (phép biến đổi):** quy tắc tạo đầu vào mới từ dữ liệu nguồn.
3. **Follow-up input (đầu vào tiếp theo):** dữ liệu sau khi áp dụng phép biến đổi.
4. **Metamorphic relation (quan hệ biến đổi):** quy tắc mô tả mối quan hệ giữa các đầu ra của những lần chạy.

Với hàm đang kiểm thử là \(f\), dữ liệu nguồn là \(x\), phép biến đổi là \(T\), ta chạy:

\[
y_1 = f(x), \qquad y_2 = f(T(x))
\]

Quan hệ biến đổi quy định điều gì phải đúng giữa \(y_1\) và \(y_2\). Ví dụ:

- **Bất biến (invariance):** \(y_2 = y_1\).
- **Đẳng biến (equivariance):** đầu ra mới phải biến đổi tương ứng với đầu vào, \(y_2 = U(y_1)\).
- **Đơn điệu (monotonicity):** khi một đại lượng đầu vào tăng, một đại lượng đầu ra không được giảm theo chiều đã quy định.
- **Bảo toàn (conservation):** một tổng hoặc đại lượng được giữ nguyên qua phép biến đổi.

Không phải mọi phép biến đổi đều yêu cầu đầu ra giống nhau. Phải viết quan hệ chính xác trước khi chọn dữ liệu.

## 2. Chọn dữ liệu từ miền áp dụng của quan hệ

Mỗi quan hệ biến đổi chỉ đúng khi các giả định của nó được thỏa mãn. Trước khi sinh dữ liệu, hãy xác định:

- Miền đầu vào hợp lệ của chức năng.
- Điều kiện riêng để phép biến đổi được áp dụng.
- Điều kiện để đầu vào sau biến đổi vẫn hợp lệ.
- Những thuộc tính nào được phép thay đổi.
- Những thuộc tính nào phải được giữ nguyên.
- Miền đầu ra mà quan hệ được định nghĩa.

Ví dụ, quan hệ “đảo thứ tự danh sách không làm thay đổi kết quả sắp xếp” chỉ có ý nghĩa nếu cả danh sách ban đầu và danh sách sau đảo đều chứa cùng các phần tử và comparator có quy tắc xác định. Nếu phép đảo vô tình loại một phần tử hoặc thay đổi kiểu dữ liệu, test không còn kiểm tra quan hệ đó.

### Bảng xác định điều kiện áp dụng

| Câu hỏi | Ví dụ với chức năng sắp xếp |
|---|---|
| Đầu vào hợp lệ là gì? | Danh sách các số thuộc kiểu và miền hỗ trợ |
| Phép biến đổi là gì? | Đảo thứ tự phần tử |
| Điều gì phải được giữ nguyên? | Tập phần tử và số lần xuất hiện |
| Điều gì được phép thay đổi? | Thứ tự đầu vào |
| Đầu vào sau biến đổi có hợp lệ không? | Có, vẫn là danh sách cùng phần tử |
| Quan hệ đầu ra là gì? | Kết quả sắp xếp phải giống nhau |

Nếu không thể trả lời rõ các câu hỏi này, quan hệ chưa đủ cụ thể để dùng làm oracle.

## 3. Dữ liệu nguồn phải làm lộ được điều cần kiểm tra

Một dữ liệu nguồn tốt không chỉ hợp lệ. Nó còn phải có khả năng phân biệt implementation đúng với implementation có lỗi.

Hãy tự hỏi:

- Dữ liệu có kích hoạt phần logic mà quan hệ muốn kiểm tra không?
- Phép biến đổi có thực sự thay đổi thuộc tính liên quan không?
- Nếu implementation bỏ qua phép biến đổi hoặc xử lý sai, assertion có phát hiện được không?
- Kết quả có thể giống nhau một cách tình cờ dù implementation sai không?
- Dữ liệu có chứa đủ phần tử hoặc trạng thái để bộc lộ lỗi không?

Ví dụ, nếu muốn kiểm tra tính bất biến của phép sắp xếp theo hoán vị, danh sách chỉ có một phần tử là dữ liệu suy biến: đảo thứ tự không thay đổi đầu vào. Một implementation luôn trả nguyên danh sách có thể vượt qua test đó. Nên có danh sách ít nhất hai phần tử, với thứ tự ban đầu khác thứ tự đã sắp xếp.

Tuy nhiên, danh sách một phần tử vẫn có giá trị như một trường hợp biên. Nó không nên là dữ liệu duy nhất cho quan hệ cần kiểm tra khả năng sắp xếp nhiều phần tử.

## 4. Tránh dữ liệu suy biến và phép biến đổi đồng nhất

Dữ liệu suy biến (degenerate data) làm quan hệ trở nên quá dễ đúng hoặc không thể phân biệt lỗi. Phép biến đổi đồng nhất (identity transformation) tạo ra đầu vào mới giống hệt đầu vào cũ, nên hai lần chạy không kiểm tra được thay đổi dự kiến.

Ví dụ:

- Đảo danh sách rỗng vẫn là danh sách rỗng.
- Đảo danh sách chỉ có một phần tử không làm thay đổi thứ tự.
- Nhân tất cả giá trị với 1 không kiểm tra được logic xử lý hệ số khác 1.
- Dịch tọa độ với vector (0, 0) không kiểm tra được tính bất biến theo tịnh tiến.
- Thêm một bản ghi không liên quan nhưng thực tế trùng điều kiện tìm kiếm có thể làm quan hệ tìm kiếm không còn đúng.

### Checklist phát hiện suy biến

- [ ] Phép biến đổi có thực sự thay đổi ít nhất một thuộc tính liên quan?
- [ ] Dữ liệu có đủ kích thước hoặc số lượng cần thiết?
- [ ] Có phần tử khác nhau để bộc lộ lỗi thứ tự hoặc so sánh không?
- [ ] Giá trị không khiến mọi nhánh đều cho cùng kết quả?
- [ ] Đầu vào sau biến đổi không bị rút về cùng một giá trị do làm tròn hoặc giới hạn?
- [ ] Quan hệ vẫn có ý nghĩa trong trường hợp đã chọn?

Không loại bỏ toàn bộ dữ liệu suy biến khỏi bộ test. Giữ chúng như các test biên riêng, đồng thời bổ sung dữ liệu có khả năng phân biệt lỗi.

## 5. Phân lớp dữ liệu nguồn theo đặc tính quan trọng

Đừng chỉ sinh ngẫu nhiên trên toàn bộ miền mà không kiểm soát cấu trúc. Chia dữ liệu thành các lớp theo thuộc tính có ảnh hưởng đến quan hệ:

| Chiều dữ liệu | Các lớp nên cân nhắc |
|---|---|
| Kích thước | Rỗng, một phần tử, nhỏ, lớn, gần giới hạn |
| Giá trị | Âm, 0, dương, cực trị, gần biên |
| Tính đa dạng | Tất cả giống nhau, phần tử duy nhất, có lặp, hỗn hợp |
| Thứ tự | Đã sắp xếp, đảo ngược, gần sắp xếp, ngẫu nhiên |
| Thiếu dữ liệu | Thiếu trường, null, rỗng, đầy đủ |
| Cấu trúc | Phẳng, lồng nhau, nhiều cấp, có quan hệ tham chiếu |
| Trạng thái | Mới tạo, đang xử lý, hoàn tất, bị hủy |
| Nguồn | UI, API, file import, dịch vụ tích hợp |

Mỗi lớp nên gắn với giả định hoặc rủi ro cụ thể. Ví dụ, nếu quan hệ phụ thuộc vào tính kết hợp của phép cộng, cần xem xét số âm, số rất lớn, số thực và thứ tự phần tử vì kiểu số có thể ảnh hưởng kết quả.

## 6. Chọn dữ liệu cho quan hệ bất biến

Quan hệ bất biến nói rằng đầu ra phải không đổi dưới một phép biến đổi hợp lệ:

\[
f(T(x)) = f(x)
\]

Ví dụ:

- Sắp xếp không phụ thuộc thứ tự ban đầu của cùng tập phần tử.
- Tổng danh sách không phụ thuộc thứ tự phần tử.
- Khoảng cách giữa hai điểm không đổi khi cả hai điểm được tịnh tiến cùng vector.
- Một truy vấn tìm kiếm có thể không đổi kết quả khi thêm bản ghi chắc chắn không liên quan, nếu hợp đồng không phụ thuộc số lượng tổng thể.

Để chọn dữ liệu:

1. Chọn một nguồn thuộc miền hợp lệ.
2. Chọn biến đổi được phép theo đặc tả.
3. Đảm bảo biến đổi không làm thay đổi các thuộc tính mà quan hệ yêu cầu giữ nguyên.
4. Đảm bảo đầu vào mới khác đầu vào cũ ở chiều cần kiểm tra.
5. Chọn dữ liệu có thể làm lộ implementation bỏ qua hoặc xử lý sai biến đổi.
6. So sánh đúng phần đầu ra mà quan hệ bảo đảm, không so sánh metadata ngoài phạm vi.

Ví dụ với tổng danh sách, hoán vị phải giữ nguyên mọi giá trị và số lần xuất hiện. Không được vừa hoán vị vừa loại bỏ phần tử rồi kỳ vọng tổng không đổi.

## 7. Chọn dữ liệu cho quan hệ đẳng biến

Quan hệ đẳng biến (equivariance) nói rằng đầu ra thay đổi theo một phép biến đổi tương ứng với đầu vào:

\[
f(T(x)) = U(f(x))
\]

Ví dụ, một hàm biến đổi tọa độ có thể phải dịch kết quả theo cùng vector khi toàn bộ điểm đầu vào được dịch. Với mô hình phân loại ảnh, một phép biến đổi ảnh có thể giữ nhãn nếu ngữ nghĩa không đổi; với mô hình phát hiện vị trí, tọa độ đầu ra cần biến đổi tương ứng.

Khi chọn dữ liệu:

- Chọn nguồn có đầu ra đủ rõ để so sánh.
- Chọn biến đổi làm thay đổi đầu ra theo dự đoán.
- Xác định phép biến đổi đầu ra U chính xác.
- Giữ các điều kiện khác không đổi.
- Tránh đầu vào đối xứng hoặc giá trị đặc biệt làm U(y) bằng y một cách tình cờ, trừ khi đó là trường hợp biên có chủ đích.

Ví dụ, nếu muốn kiểm tra dịch tọa độ, chọn điểm không nằm tại gốc và vector dịch khác vector 0. Nếu chọn điểm (0, 0) và vector (0, 0), test không thể chứng minh hệ thống xử lý tịnh tiến đúng.

## 8. Chọn dữ liệu cho quan hệ đơn điệu

Quan hệ đơn điệu mô tả chiều thay đổi của đầu ra khi đầu vào tăng hoặc giảm theo một quy tắc:

\[
x_1 \leq x_2 \Rightarrow f(x_1) \leq f(x_2)
\]

Hoặc có thể là quan hệ không tăng:

\[
x_1 \leq x_2 \Rightarrow f(x_1) \geq f(x_2)
\]

Ví dụ:

- Phí theo trọng lượng có thể không giảm khi trọng lượng tăng trong cùng một khu vực và cùng chính sách.
- Số lượng còn lại không tăng sau khi bán thêm hàng.
- Hạn mức đã sử dụng không giảm khi ghi nhận thêm một khoản sử dụng.

Chọn cặp dữ liệu có thứ tự rõ ràng và chỉ thay đổi biến được quy định. Giữ nguyên zone, loại khách hàng, phiên bản chính sách và các yếu tố khác có thể ảnh hưởng đầu ra.

Không dùng quan hệ đơn điệu nếu đặc tả cho phép bậc phí, giảm giá theo ngưỡng hoặc quy tắc phi tuyến làm chiều thay đổi khác nhau. Khi có ngưỡng, chọn dữ liệu ở cùng miền chính sách hoặc xác định quan hệ riêng cho từng khoảng.

## 9. Chọn dữ liệu cho quan hệ bảo toàn

Quan hệ bảo toàn nói rằng một đại lượng hoặc tổng hợp được giữ nguyên qua phép biến đổi:

- Tổng tiền được chia thành nhiều dòng nhưng tổng vẫn giữ nguyên.
- Phân vùng danh sách thành các nhóm rồi gộp lại phải giữ đủ phần tử.
- Phân phối dữ liệu theo shard rồi hợp nhất phải bảo toàn số bản ghi và nội dung.
- Chuyển đổi đơn vị phải giữ nguyên đại lượng vật lý sau quy đổi.

Để dữ liệu nguồn có ý nghĩa:

- Có nhiều thành phần để phép chia/gộp thực sự hoạt động.
- Có giá trị khác nhau, không chỉ toàn số 0 hoặc cùng một giá trị.
- Có trường hợp lẻ hoặc phần dư nếu phép chia có thể làm tròn.
- Có định danh duy nhất để phát hiện mất hoặc nhân đôi phần tử.
- Có dữ liệu biên về số lượng và độ lớn.

Ví dụ, khi kiểm tra chia một danh sách thành các trang rồi ghép lại, chọn danh sách dài hơn một trang, có phần tử ở đầu, giữa và cuối, cùng một phần tử định danh duy nhất. Danh sách rỗng và danh sách vừa đúng một trang vẫn nên có test riêng.

## 10. Ví dụ đầy đủ: chọn dữ liệu nguồn cho phép sắp xếp

Giả sử hàm sort phải sắp xếp tăng dần và không làm mất hoặc nhân đôi phần tử. Quan hệ metamorphic được chọn:

**Hoán vị đầu vào không làm thay đổi kết quả đã sắp xếp.**

### Điều kiện áp dụng

- Đầu vào là danh sách các giá trị mà comparator hỗ trợ.
- Comparator xác định thứ tự nhất quán.
- Phép hoán vị chỉ thay đổi thứ tự, không thay đổi phần tử hoặc số lần xuất hiện.
- Đầu ra được so sánh theo đúng quy tắc xử lý giá trị trùng.

### Dữ liệu nguồn nên chọn

| Lớp | Ví dụ | Mục đích |
|---|---|---|
| Nhiều phần tử lộn xộn | [7, 2, 9, 1] | Bộc lộ lỗi không sắp xếp |
| Đã tăng dần | [1, 2, 7, 9] | Kiểm tra đầu vào đã đúng thứ tự |
| Giảm dần | [9, 7, 2, 1] | Kiểm tra trường hợp đảo thứ tự |
| Có phần tử trùng | [4, 2, 4, 1] | Phát hiện mất hoặc nhân đôi phần tử |
| Âm, 0, dương | [-3, 0, 5, -1] | Kiểm tra so sánh nhiều miền |
| Một phần tử | [5] | Trường hợp biên |
| Rỗng | [] | Trường hợp biên |

Với quan hệ hoán vị, test có sức phân biệt cao nên có ít nhất một danh sách không rỗng, nhiều phần tử và không ở thứ tự đã sắp xếp. Các trường hợp rỗng và một phần tử bổ sung kiểm tra biên.

### Định nghĩa test

~~~text
Source input:
  [7, 2, 9, 1, 2]

Transformation:
  Reverse the list

Follow-up input:
  [2, 1, 9, 2, 7]

Metamorphic relation:
  sort(source) == sort(follow-up)

Additional properties:
  - output is non-decreasing
  - output multiset equals input multiset
~~~

Assertion đầu kiểm tra quan hệ giữa hai lần chạy. Hai assertion bổ sung kiểm tra kết quả sắp xếp và bảo toàn phần tử. Nếu chỉ so sánh hai đầu ra, hai lần chạy cùng sai theo một cách vẫn có thể PASS; vì vậy, kết hợp quan hệ biến đổi với các thuộc tính độc lập khi có thể.

## 11. Ví dụ: tổng danh sách và quan hệ hoán vị

Với hàm tính tổng:

\[
sum(permutation(x)) = sum(x)
\]

Phép biến đổi là hoán vị danh sách. Dữ liệu nguồn cần:

- Có ít nhất hai phần tử để thứ tự có thể thay đổi.
- Có giá trị khác nhau để tránh trường hợp suy biến.
- Có thể có số âm, số 0 và số dương nếu miền hỗ trợ.
- Có tổng không quá giới hạn biểu diễn, trừ khi test đang kiểm tra overflow.

Ví dụ:

~~~text
Source:
  [12, -5, 0, 8]

Transformation:
  [8, 0, 12, -5]

Expected relation:
  sum(source) == sum(transformed)
  both totals equal 15
~~~

Nếu dùng số thực dấu phẩy động, phép cộng có thể không kết hợp chính xác do sai số làm tròn. Khi đó, quan hệ phải dùng kiểu số hoặc tolerance theo hợp đồng; không mặc định hai thứ tự cộng cho kết quả bitwise giống hệt nhau.

## 12. Ví dụ: dịch hình học và chọn dữ liệu không đối xứng

Giả sử hàm tính khoảng cách giữa hai điểm trong mặt phẳng:

\[
d(P,Q) = \sqrt{(x_P-x_Q)^2 + (y_P-y_Q)^2}
\]

Quan hệ: nếu tịnh tiến cả P và Q cùng vector V, khoảng cách không đổi.

### Chọn dữ liệu

- Hai điểm phải khác nhau để khoảng cách không suy biến về 0.
- Vector dịch phải khác (0, 0).
- Tọa độ sau dịch phải nằm trong miền hỗ trợ.
- Chọn tọa độ không quá lớn gây overflow ở bình phương nếu implementation có giới hạn.
- Có thể chọn điểm ở các góc phần tư khác nhau để kiểm tra dấu.

~~~text
P = (2, 3)
Q = (8, 7)
V = (5, -2)

P' = P + V = (7, 1)
Q' = Q + V = (13, 5)

Expected:
  distance(P, Q) == distance(P', Q')
~~~

Nếu chọn V = (0, 0), phép biến đổi không làm thay đổi dữ liệu và test không kiểm tra được tính bất biến theo tịnh tiến. Nếu chọn P = Q, khoảng cách bằng 0 trước và sau; trường hợp này hữu ích như một biên nhưng không đủ để chứng minh hành vi với hai điểm phân biệt.

## 13. Ví dụ: tìm kiếm và thêm dữ liệu không liên quan

Giả sử hệ thống tìm kiếm tài liệu theo từ khóa. Có thể xây dựng quan hệ:

**Thêm một tài liệu chắc chắn không khớp truy vấn không được làm mất các kết quả đã khớp**, trong phạm vi hợp đồng không phụ thuộc giới hạn top-N hoặc xếp hạng toàn cục.

Đây là điều kiện quan trọng: nếu API chỉ trả top 10, việc thêm tài liệu có điểm cao hơn có thể đẩy một kết quả cũ ra khỏi trang đầu. Quan hệ “kết quả không đổi” khi đó không đúng.

### Chọn dữ liệu nguồn

- Truy vấn phải có ít nhất một tài liệu khớp để kiểm tra việc bảo toàn kết quả.
- Có thể có nhiều tài liệu khớp với nội dung khác nhau.
- Tài liệu được thêm phải chắc chắn không khớp theo analyzer/tokenizer của hệ thống.
- Giữ nguyên người dùng, quyền truy cập, filter, index version và cấu hình xếp hạng.
- Nếu có pagination hoặc top-N, xác định quan hệ theo tập kết quả đầy đủ hoặc theo phần kết quả được hợp đồng bảo đảm.

### Quan hệ nên viết rõ

~~~text
Source dataset D:
  contains documents matching query q

Transformation:
  D' = D + one document that cannot match q

Expected:
  every previously matching document remains in the full matching set
  no newly added document appears in the matching set
~~~

Nếu chỉ kiểm tra số lượng kết quả, test có thể bỏ sót việc một tài liệu cũ bị thay bằng tài liệu khác. So sánh định danh tập kết quả và các thuộc tính mà hợp đồng bảo đảm.

## 14. Dữ liệu nguồn cho hệ thống học máy

Metamorphic testing có thể hữu ích khi đầu ra của mô hình học máy khó dự đoán chính xác. Nhưng quan hệ phụ thuộc rất mạnh vào tác vụ và giả định dữ liệu.

Ví dụ:

- Với bài toán phân loại ảnh, lật ngang có thể giữ nhãn cho một số lớp ảnh, nhưng không đúng với mọi lớp hoặc mọi hướng nhìn.
- Với bài toán phát hiện đối tượng, lật ảnh có thể yêu cầu biến đổi tọa độ bounding box tương ứng.
- Với nhận dạng giọng nói, thay đổi âm lượng trong một khoảng hợp lý có thể không đổi nội dung nhận dạng, nhưng quá nhỏ hoặc clipping có thể làm thay đổi kết quả.
- Với mô hình dịch, thay đổi định dạng khoảng trắng có thể không đổi nội dung, nhưng thay dấu câu hoặc từ đồng nghĩa không phải lúc nào cũng bảo toàn ý nghĩa.

### Tiêu chí chọn nguồn

1. Chọn mẫu có nhãn hoặc ngữ nghĩa đã được xác minh.
2. Xác định phép biến đổi thực sự bảo toàn ngữ nghĩa trong phạm vi tác vụ.
3. Tránh mẫu đối xứng hoặc quá đơn giản khiến phép biến đổi không tạo khác biệt quan sát.
4. Giữ các đặc tính khác không đổi.
5. Xác định phép biến đổi đầu ra nếu tác vụ là equivariance.
6. Đưa vào trường hợp mà biến đổi không còn hợp lệ như negative control riêng, không áp dụng quan hệ sai cho chúng.

Không khẳng định một phép biến đổi ảnh, âm thanh hoặc văn bản luôn bảo toàn nhãn. Phải chứng minh giả định đó cho lớp dữ liệu và miền sử dụng cụ thể.

## 15. Chọn cặp dữ liệu nguồn và follow-up có kiểm soát

Trong metamorphic testing, hai đầu vào có quan hệ với nhau. Không nên sinh độc lập cả hai rồi hy vọng chúng tình cờ thỏa phép biến đổi.

Quy trình phù hợp:

1. Sinh source input từ generator có constraint.
2. Kiểm tra source input thuộc miền hợp lệ.
3. Áp dụng transformation đã định nghĩa.
4. Kiểm tra follow-up input vẫn thuộc miền áp dụng.
5. Chạy SUT với cả hai đầu vào trong điều kiện tương đương.
6. So sánh đầu ra bằng metamorphic relation.

Ví dụ pseudocode:

~~~ts
for (const source of generatedSources) {
  assert(isValidSource(source));

  const followUp = transform(source);
  assert(isValidFollowUp(followUp));

  const first = systemUnderTest(source);
  const second = systemUnderTest(followUp);

  assertMetamorphicRelation(first, second, source, followUp);
}
~~~

Đây là pseudocode. Trong test thực tế, cần ghi lại source, follow-up, transformation và output để khi thất bại có thể tái hiện.

### Sinh dữ liệu có ràng buộc

Generator nên tạo dữ liệu nguồn đáp ứng:

- Kiểu dữ liệu và schema.
- Ràng buộc nghiệp vụ.
- Điều kiện riêng của metamorphic relation.
- Các lớp cần phủ.
- Giới hạn kích thước và tài nguyên.

Transformation nên có kiểm tra hoặc hợp đồng riêng. Không âm thầm sửa follow-up để làm nó hợp lệ nếu việc sửa làm thay đổi ý nghĩa phép biến đổi.

## 16. Kiểm soát các yếu tố ngoài phép biến đổi

Khi so sánh hai lần chạy, chỉ nên thay đổi yếu tố mà transformation cho phép. Những yếu tố khác cần được giữ cố định hoặc kiểm soát:

- Phiên bản dữ liệu và cấu hình.
- Người dùng, quyền và tenant.
- Thời điểm hoặc clock.
- Locale và timezone.
- Feature flags.
- Random seed của SUT nếu kết quả phải xác định.
- Trạng thái database và cache.
- Phiên bản mô hình hoặc policy.
- Dịch vụ bên ngoài.

Nếu hai lần chạy dùng hai snapshot dữ liệu khác nhau, quan hệ có thể thất bại vì môi trường thay đổi chứ không phải transformation. Với hệ thống stateful, hãy tạo hai môi trường độc lập từ cùng một trạng thái ban đầu hoặc reset theo một quy trình xác định.

## 17. Chọn dữ liệu cho hệ thống có trạng thái

Với chức năng phụ thuộc trạng thái, dữ liệu nguồn không chỉ là payload mà còn gồm trạng thái ban đầu và lịch sử liên quan.

Ví dụ, kiểm tra quan hệ “thêm một mặt hàng không liên quan không làm thay đổi số dư tài khoản” cần kiểm soát:

- Cùng trạng thái tài khoản ban đầu.
- Cùng quyền và tenant.
- Cùng chính sách phí.
- Cùng thời điểm đánh giá.
- Hai lần chạy không chia sẻ dữ liệu đã bị biến đổi từ lần trước.

Nếu chạy tuần tự trên cùng một tài khoản, lần chạy thứ hai có thể nhận trạng thái đã bị thay đổi. Khi đó, quan hệ so sánh không còn hợp lệ.

### Cách tạo hai lần chạy độc lập

- Tạo hai fixture tương đương từ cùng snapshot.
- Dùng hai namespace hoặc hai tài khoản test riêng.
- Khôi phục trạng thái trước mỗi lần chạy.
- Chỉ dùng một đối tượng nếu thao tác được chứng minh không làm thay đổi trạng thái liên quan.

Không reset bằng cách xóa dữ liệu ngoài phạm vi quyền test. Dùng cơ chế fixture hoặc sandbox được thiết kế cho kiểm thử.

## 18. Chọn giá trị biên và kích thước dữ liệu

Quan hệ metamorphic cần được kiểm tra ở nhiều quy mô và gần các giới hạn:

| Chiều | Ví dụ giá trị |
|---|---|
| Kích thước | 0, 1, 2, nhiều phần tử, giới hạn tối đa |
| Ngưỡng số | L−1, L, L+1 |
| Giá trị số | Âm, 0, dương, cực trị |
| Độ dài chuỗi | Rỗng, 1 ký tự, giới hạn, vượt giới hạn |
| Tọa độ/thời gian | Biên miền, gần biên, ngoài miền |
| Số bản ghi | Không có, một, nhiều, trùng định danh |
| Tỷ lệ biến đổi | Không đổi, thay đổi nhỏ, thay đổi lớn nhưng hợp lệ |

Không chỉ chọn L−1, L và L+1 theo thói quen. Trước tiên xác định đơn vị và ngưỡng của yêu cầu, sau đó chọn giá trị biên có thể làm quan hệ đổi hoặc ngừng áp dụng.

Ví dụ, quan hệ phí không giảm theo trọng lượng có thể đúng trong một bậc phí nhưng không thể so sánh hai giá trị nằm ở hai policy version khác nhau. Chọn cặp ở cùng policy version và xác định rõ cách xử lý đúng tại ngưỡng.

## 19. Phép biến đổi cần đủ mạnh nhưng vẫn hợp lệ

Transformation phải tạo ra thay đổi đủ lớn để phát hiện lỗi, nhưng không được phá vỡ giả định của quan hệ.

| Loại biến đổi | Ví dụ | Điều cần kiểm soát |
|---|---|---|
| Hoán vị | Đổi thứ tự phần tử | Giữ nguyên multiset |
| Thêm phần tử | Thêm bản ghi không liên quan | Chứng minh phần tử mới thật sự không liên quan |
| Nhân tỷ lệ | Nhân mọi số với hệ số k | Xác định k và miền số không overflow |
| Tịnh tiến | Cộng cùng vector vào tọa độ | Không vượt miền tọa độ |
| Đổi đơn vị | kg sang g | Dùng hệ số quy đổi chính xác |
| Chia/gộp | Chia danh sách thành trang rồi gộp | Không mất hoặc nhân đôi phần tử |
| Chuẩn hóa định dạng | Thay đổi biểu diễn tương đương | Không đổi ngữ nghĩa hoặc ký tự có ý nghĩa |

Nếu transformation quá yếu, test có thể không phân biệt được lỗi. Nếu quá mạnh, test có thể tạo follow-up ngoài miền áp dụng hoặc thay đổi nhiều biến cùng lúc khiến khó xác định nguyên nhân.

### Thử nhiều mức biến đổi

Với phép biến đổi tham số hóa, chọn:

- Giá trị nhỏ nhất khác identity.
- Giá trị điển hình.
- Giá trị gần giới hạn.
- Giá trị khiến kết quả thay đổi đáng kể nhưng vẫn hợp lệ.

Ví dụ với hệ số nhân, k = 1 là identity; có thể giữ làm trường hợp biên nhưng cần thêm k khác 1, chẳng hạn 2 hoặc một phân số hợp lệ theo miền dữ liệu.

## 20. Negative control: khi nào quan hệ không được áp dụng?

Một bộ test tốt cũng cần biết giới hạn của quan hệ. Negative control là dữ liệu được chọn có chủ đích để vi phạm một giả định, qua đó xác minh rằng test harness hoặc quy tắc không áp dụng quan hệ một cách mù quáng.

Ví dụ:

- Quan hệ tổng bất biến theo hoán vị không áp dụng nếu phép biến đổi đồng thời loại một phần tử.
- Quan hệ giữ nhãn ảnh sau lật ngang không áp dụng cho lớp mà hướng trái/phải mang ý nghĩa.
- Quan hệ tìm kiếm không đổi kết quả có thể không áp dụng khi API chỉ trả top-N và tài liệu mới có điểm xếp hạng cao hơn.
- Quan hệ đơn điệu phí vận chuyển có thể cần tách theo từng bậc giá hoặc phiên bản chính sách.

Negative control không nhất thiết là test để khẳng định quan hệ thất bại. Nó giúp kiểm tra rằng điều kiện áp dụng được mô hình hóa đúng và test không tạo ra kết luận sai khi giả định không còn đúng.

## 21. Kết hợp metamorphic relation với các kỹ thuật chọn test khác

Metamorphic testing không thay thế phân lớp tương đương, giá trị biên hoặc kiểm thử trạng thái. Có thể kết hợp:

- **Equivalence partitioning:** chọn source input đại diện cho từng lớp mà quan hệ áp dụng.
- **Boundary value analysis:** chọn cặp nguồn/follow-up ở gần ngưỡng.
- **Decision table:** chọn tổ hợp điều kiện để quyết định quan hệ có áp dụng không.
- **State transition testing:** chọn trạng thái ban đầu và chuỗi thao tác trước khi biến đổi.
- **Risk-based testing:** ưu tiên quan hệ có tác động lớn như tiền, quyền truy cập, tồn kho và dữ liệu.
- **Property-based generation:** sinh nhiều source input trong từng lớp có ràng buộc.

Ví dụ với chuyển đổi tiền tệ, có thể chọn:

- Các cặp tiền có tỷ giá hỗ trợ.
- Số tiền 0, nhỏ, lớn và gần giới hạn.
- Cặp nguồn và follow-up đổi qua lại đơn vị.
- Kiểm tra sai số làm tròn theo chính sách.

Không giả định chuyển đổi A sang B rồi B sang A luôn khôi phục chính xác giá trị ban đầu nếu có làm tròn. Quan hệ phải tính đến precision và quy tắc làm tròn đã công bố.

## 22. Assertion cho quan hệ biến đổi

Assertion cần so sánh đúng phần đầu ra mà quan hệ cam kết:

- So sánh chính xác khi đầu ra là số nguyên hoặc định danh.
- Dùng tolerance được đặc tả cho số thực.
- So sánh tập phần tử khi thứ tự không có ý nghĩa.
- So sánh thứ tự khi hợp đồng quy định thứ tự.
- So sánh các trường nghiệp vụ, không nhất thiết toàn bộ metadata.
- Xác minh cả quan hệ đầu ra và thuộc tính cơ bản của từng đầu ra.

Ví dụ với sort:

~~~text
assert sort(x) == sort(permutation(x))
assert isNonDecreasing(sort(x))
assert multiset(sort(x)) == multiset(x)
~~~

Ví dụ với tịnh tiến:

~~~text
assertApproximatelyEqual(
  distance(P, Q),
  distance(translate(P, V), translate(Q, V)),
  toleranceFromContract
)
~~~

Không tự đặt tolerance quá rộng để test dễ PASS. Tolerance phải dựa trên độ chính xác, kiểu số và yêu cầu sản phẩm.

### Tránh cùng một lỗi ở cả hai vế so sánh

Nếu cả hai lần chạy dùng cùng một implementation sai, quan hệ có thể vẫn đúng. Ví dụ, một hàm sort luôn trả danh sách theo thứ tự từ điển thay vì thứ tự số; hai đầu vào hoán vị vẫn có thể cho cùng kết quả sai.

Vì vậy, bổ sung assertion độc lập khi có thể:

- Kết quả tăng dần theo comparator đặc tả.
- Bảo toàn phần tử.
- Tổng hoặc số lượng đúng theo oracle đơn giản.
- Ràng buộc miền đầu ra.

Metamorphic relation là một oracle hữu ích, nhưng không nên xem nó là bằng chứng duy nhất cho mọi yêu cầu.

## 23. Điều tra khi quan hệ biến đổi thất bại

Khi hai lần chạy vi phạm quan hệ, lưu:

- Source input nguyên gốc.
- Transformation và tham số.
- Follow-up input sau biến đổi.
- Output của lần chạy thứ nhất và thứ hai.
- Quan hệ kỳ vọng và kết quả so sánh.
- Trạng thái ban đầu của hệ thống nếu có.
- Seed và generator metadata nếu dữ liệu được sinh.
- Phiên bản SUT, policy và cấu hình.
- Trace hoặc correlation ID cho hệ thống bất đồng bộ.

Sau đó kiểm tra theo thứ tự:

1. Source input có hợp lệ không?
2. Transformation có đúng định nghĩa không?
3. Follow-up input có còn trong miền áp dụng không?
4. Các yếu tố ngoài phép biến đổi có được giữ cố định không?
5. Quan hệ kỳ vọng có đúng với đặc tả không?
6. Có phải lỗi SUT, test harness, generator hay môi trường?

Không vội kết luận lỗi SUT khi transformation đã tạo dữ liệu không hợp lệ. Ngược lại, không loại bỏ phản chứng chỉ vì nó bất ngờ; hãy xác minh từng giả định bằng dữ liệu và bằng chứng.

## 24. Mẫu mô tả một metamorphic test

~~~text
Test ID: MT-SORT-001
Requirement: REQ-SORT-01

Function under test:
  sortAscending(items)

Source input domain:
  List of supported finite numeric values
  Length >= 2 for the non-degenerate case

Source data:
  [7, 2, 9, 1, 2]

Preconditions:
  - Comparator is the specified numeric comparator.
  - Input values are within supported range.

Transformation:
  Reverse the source list.

Follow-up input:
  [2, 1, 9, 2, 7]

Expected metamorphic relation:
  sort(source) == sort(follow-up)

Additional assertions:
  - Output is non-decreasing.
  - Output multiset equals source multiset.

Controlled factors:
  Same comparator, runtime and configuration.

Evidence:
  Source, transformed input, both outputs and assertion results.
~~~

Mẫu này làm rõ vì sao dữ liệu được chọn, phép biến đổi thay đổi điều gì và assertion nào chứng minh quan hệ.

## 25. Những lỗi thường gặp khi chọn dữ liệu nguồn

1. **Chọn dữ liệu ngoài miền áp dụng.** Quan hệ bị kiểm tra trong trường hợp đặc tả không bảo đảm.
2. **Chỉ dùng dữ liệu suy biến.** Phép biến đổi không làm thay đổi dữ liệu hoặc đầu ra.
3. **Transformation là identity.** Hai lần chạy thực chất dùng cùng một đầu vào.
4. **Thay đổi nhiều yếu tố không kiểm soát.** Không biết quan hệ thất bại vì yếu tố nào.
5. **Follow-up không còn hợp lệ.** Phép biến đổi phá vỡ schema hoặc ràng buộc nghiệp vụ.
6. **Không xét ngưỡng.** Quan hệ có thể đúng trong một lớp nhưng sai qua ranh giới chính sách.
7. **Dữ liệu không đủ phân biệt lỗi.** Implementation sai vẫn tạo ra hai đầu ra có quan hệ đúng một cách tình cờ.
8. **Bỏ qua trạng thái ban đầu.** Hai lần chạy stateful không thể so sánh công bằng.
9. **Giả định phép biến đổi bảo toàn ngữ nghĩa.** Đặc biệt nguy hiểm với ảnh, văn bản, âm thanh và dữ liệu học máy.
10. **So sánh sai phần đầu ra.** So sánh toàn bộ metadata hoặc bỏ qua trường quan trọng.
11. **Không có assertion độc lập.** Cùng một lỗi có thể xuất hiện ở cả hai đầu ra và vẫn thỏa quan hệ.
12. **Không lưu source và follow-up.** Khó tái hiện khi test thất bại.

## 26. Checklist trước khi chốt dữ liệu nguồn

- [ ] Quan hệ biến đổi đã được viết rõ bằng công thức hoặc quy tắc có thể kiểm tra.
- [ ] Miền hợp lệ của source input được xác định.
- [ ] Điều kiện để transformation được áp dụng được ghi rõ.
- [ ] Follow-up input vẫn thuộc miền hợp lệ của quan hệ.
- [ ] Biết chính xác thuộc tính nào thay đổi và thuộc tính nào phải giữ nguyên.
- [ ] Dữ liệu nguồn không chỉ gồm trường hợp suy biến.
- [ ] Có trường hợp biên và lớp dữ liệu quan trọng.
- [ ] Transformation khác identity trong các test cần kiểm tra biến đổi thực sự.
- [ ] Dữ liệu có khả năng phân biệt implementation đúng và sai.
- [ ] Các yếu tố môi trường và trạng thái ngoài phép biến đổi được kiểm soát.
- [ ] Với hệ thống stateful, hai lần chạy có trạng thái ban đầu tương đương.
- [ ] Negative control được dùng để xác định giới hạn quan hệ khi cần.
- [ ] Assertion so sánh đúng đầu ra theo quan hệ và có kiểm tra độc lập phù hợp.
- [ ] Source, transformation, follow-up và output được lưu để tái hiện.

## 27. Bài tập áp dụng

Một dịch vụ tính phí giao hàng nhận trọng lượng, khu vực, loại khách hàng và phiên bản chính sách. Yêu cầu nêu rằng trong cùng một khu vực, cùng loại khách hàng và cùng phiên bản chính sách, phí không giảm khi trọng lượng tăng.

Hãy thực hiện:

1. Viết miền hợp lệ và điều kiện áp dụng của quan hệ đơn điệu.
2. Chọn một source input và một follow-up input chỉ khác trọng lượng.
3. Chọn các cặp trọng lượng ở cùng bậc phí, qua ngưỡng và gần giới hạn cho phép.
4. Xác định trường hợp nào không được so sánh chung vì policy version hoặc loại khách hàng khác nhau.
5. Tạo negative control khi một đầu vào nằm ngoài miền trọng lượng hợp lệ.
6. Xác định assertion cho quan hệ không giảm và assertion độc lập về phí không âm, currency và trạng thái phản hồi.
7. Thiết kế generator sinh cặp dữ liệu có ràng buộc thay vì sinh hai đầu vào độc lập.
8. Xác định dữ liệu và metadata cần lưu khi quan hệ thất bại để tái hiện.

**Tiêu chí tự đánh giá:** Source và follow-up đều hợp lệ; chỉ thay đổi biến được phép; quan hệ được áp dụng đúng phạm vi; dữ liệu đủ phân biệt lỗi; các ngưỡng được kiểm tra; assertion không dựa vào giả định ngoài đặc tả.

Quan hệ biến đổi chỉ tạo ra bằng chứng tốt khi dữ liệu nguồn được chọn đúng miền, phép biến đổi giữ đúng giả định và follow-up vẫn nằm trong phạm vi quan hệ. Khi nhóm chủ động chọn dữ liệu có sức phân biệt, kiểm soát trạng thái và xác minh cả quan hệ lẫn thuộc tính đầu ra độc lập, metamorphic testing có thể phát hiện lỗi ngay cả khi không có oracle cho từng đầu vào riêng lẻ.
